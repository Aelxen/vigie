"""Accès à l'API de Wikipédia et aux scores de Lift Wing.

`lire` et `ecrire` n'acceptent chacun que les modules d'API de leur liste.
L'écriture exige une session ouverte, avec le compte ou un mot de passe de robot.
"""

import gzip
import http.cookiejar
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from dataclasses import dataclass

from . import VERSION

API = "https://fr.wikipedia.org/w/api.php"
LIFTWING = (
    "https://api.wikimedia.org/service/lw/inference/v1/models/"
    "revertrisk-language-agnostic:predict"
)
MODULES_LECTURE = {"query", "compare"}
# Seuls modules d'écriture, avec leur jeton.
JETONS = {"edit": "csrf", "rollback": "rollback", "delete": "csrf", "block": "csrf"}
SESSION_PERDUE = {"assertuserfailed", "assertnameduserfailed"}

# Limites de Wikimedia par minute : 10 sans contact dans le User-Agent, 200 avec,
# 2 000 pour un compte expérimenté connecté. On reste en dessous, car elles sont
# partagées avec le navigateur. Lift Wing ne voit pas la session de frwiki.
BUDGET_ANONYME = 8
BUDGET_IDENTIFIE = 120
BUDGET_CONNECTE = 600
# Part du budget que les tâches de fond laissent aux diffs demandés à l'écran.
RESERVE_INTERACTIF = 0.25


class ErreurApi(Exception):
    """Échec d'une requête, avec un message affichable."""

    def __init__(self, message, code=""):
        super().__init__(message)
        self.code = code


class LimiteAtteinte(ErreurApi):
    """Le budget de requêtes est épuisé pour `attente` secondes."""

    def __init__(self, message, attente):
        super().__init__(message, "limite")
        self.attente = attente


@dataclass(frozen=True)
class Etape:
    """Information que Wikipédia demande encore, comme un code de vérification."""

    message: str
    champs: tuple  # couples (nom, libellé)


class Limiteur:
    """Fenêtre glissante d'une minute, avec pause imposée après un HTTP 429."""

    def __init__(self, budget, horloge=time.monotonic):
        self.budget = budget
        self._horloge = horloge
        self._envois = deque()
        self._reprise = 0.0
        self._verrou = threading.Lock()

    def _purger(self, maintenant):
        while self._envois and maintenant - self._envois[0] >= 60:
            self._envois.popleft()

    def reserver(self, fond):
        """Réserve un envoi et renvoie 0, ou renvoie l'attente en secondes."""
        with self._verrou:
            maintenant = self._horloge()
            if maintenant < self._reprise:
                return self._reprise - maintenant
            self._purger(maintenant)
            plafond = self.budget
            if fond:
                plafond = max(1, int(self.budget * (1 - RESERVE_INTERACTIF)))
            if len(self._envois) < plafond:
                self._envois.append(maintenant)
                return 0.0
            return 60 - (maintenant - self._envois[len(self._envois) - plafond])

    def suspendre(self, secondes):
        with self._verrou:
            self._reprise = max(self._reprise, self._horloge() + secondes)

    def utilises(self):
        with self._verrou:
            self._purger(self._horloge())
            return len(self._envois)


def user_agent(utilisateur):
    """User-Agent conforme : outil, version et page de contact de l'opérateur."""
    if not utilisateur:
        return f"Vigie/{VERSION}"
    page = urllib.parse.quote(utilisateur.replace(" ", "_"), safe="")
    return f"Vigie/{VERSION} (https://fr.wikipedia.org/wiki/Utilisateur:{page})"


class Client:
    def __init__(self, utilisateur=""):
        self._verrou = threading.Lock()
        self.identifier(utilisateur)

    def identifier(self, utilisateur):
        """Mode consultation : `utilisateur` sert de contact, sans connexion."""
        self.utilisateur = utilisateur
        self.identifie = bool(utilisateur)
        self.connecte = False
        self._identifiants = None
        self._jetons = {}
        self._agent = user_agent(utilisateur)
        self._ouvrir_session()
        self.limiteur = Limiteur(BUDGET_IDENTIFIE if utilisateur else BUDGET_ANONYME)
        self._limiteur_scores = Limiteur(BUDGET_IDENTIFIE)

    def _ouvrir_session(self):
        self._temoins = http.cookiejar.CookieJar()
        self._session = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._temoins)
        )

    def connecter(self, identifiant, mot_de_passe):
        """Ouvre une session. Renvoie une Etape s'il manque un code, sinon None.

        « Compte@robot » passe par le mot de passe de robot, un nom simple par la
        connexion habituelle. Seul le premier est gardé en mémoire, pour rouvrir
        une session perdue.
        """
        self.identifier(identifiant.split("@")[0])
        if "@" not in identifiant:
            return self._etape({
                "username": identifiant, "password": mot_de_passe, "rememberMe": "1",
                "loginreturnurl": "https://fr.wikipedia.org/",
            }, self._jeton_connexion())
        self._authentifier(identifiant, mot_de_passe)
        self._identifiants = (identifiant, mot_de_passe)
        self._ouvrir(self.utilisateur)
        return None

    def completer(self, valeurs):
        """Répond à une Etape. Renvoie l'étape suivante, ou None si c'est fini."""
        return self._etape({**valeurs, "logincontinue": "1"}, self._jeton_etape)

    def _jeton_connexion(self):
        reponse = self._appeler({"action": "query", "meta": "tokens", "type": "login"})
        return reponse["query"]["tokens"]["logintoken"]

    def _etape(self, parametres, jeton):
        self._jeton_etape = jeton
        r = self._appeler({
            "action": "clientlogin", "loginmessageformat": "none",
            "loginmergerequestfields": "1", "logintoken": jeton, **parametres,
        }, post=True)["clientlogin"]
        if r["status"] == "PASS":
            self._ouvrir(r["username"])
            return None
        code = r.get("messagecode", "")
        if r["status"] == "UI":
            champs = tuple(
                (nom, c.get("label") or nom) for nom, c in r.get("fields", {}).items()
                if c.get("type") in ("string", "password") and not nom.startswith("wmevents")
            )
            if champs:
                return Etape(code, champs)
            raise ErreurApi("Ce compte demande une clé de sécurité, que Vigie ne sait pas lire. "
                            "Utilise un mot de passe de robot", "connexion")
        raison = {"wrongpassword": "nom ou mot de passe incorrect",
                  "login-throttled": "trop d'essais, attends quelques minutes"}.get(code, code)
        raise ErreurApi(f"Connexion refusée : {raison or r['status']}", "connexion")

    def _ouvrir(self, compte):
        self.utilisateur = compte
        self.identifie = self.connecte = True
        self._agent = user_agent(compte)
        self.limiteur = Limiteur(BUDGET_CONNECTE)

    def session(self):
        """Témoins durables de la session, à garder d'un lancement à l'autre."""
        return json.dumps([[c.name, c.value, c.domain, c.path, c.expires, c.secure]
                           for c in self._temoins if c.expires], separators=(",", ":"))

    def reprendre(self, compte, session):
        """Rouvre une session gardée, ou échoue si Wikipédia ne la reconnaît plus."""
        self.identifier(compte)
        try:
            for nom, valeur, domaine, chemin, expire, sur in json.loads(session):
                self._temoins.set_cookie(http.cookiejar.Cookie(
                    0, nom, valeur, None, False, domaine, True, domaine.startswith("."),
                    chemin, True, sur, expire, False, None, None, {}))
        except (ValueError, TypeError, AttributeError) as e:
            raise ErreurApi("Session illisible", "session") from e
        self._ouvrir(compte)
        self.lire(action="query", meta="userinfo")

    def _authentifier(self, identifiant, mot_de_passe):
        self._ouvrir_session()
        self._jetons = {}
        reponse = self._appeler({
            "action": "login", "lgname": identifiant, "lgpassword": mot_de_passe,
            "lgtoken": self._jeton_connexion(),
        }, post=True)["login"]
        if reponse.get("result") != "Success":
            raison = reponse.get("reason", "")
            if isinstance(raison, dict):
                raison = raison.get("text", "")
            raise ErreurApi(f"Connexion refusée. {raison}".strip().rstrip("."), "connexion")
        self.utilisateur = reponse["lgusername"]

    def _reconnecter(self):
        with self._verrou:
            self._authentifier(*self._identifiants)

    def lire(self, fond=False, **parametres):
        if parametres.get("action") not in MODULES_LECTURE:
            raise ValueError("Module d'API absent de la liste de lecture.")
        return self._avec_session(lambda: self._appeler(self._signer(parametres), fond=fond))

    def ecrire(self, module, **parametres):
        """Publie une modification. Une réponse perdue n'est jamais renvoyée."""
        if module not in JETONS:
            raise ValueError("Module d'API absent de la liste d'écriture.")
        if not self.connecte:
            raise ErreurApi("Connecte-toi pour agir sur frwiki")

        def publier():
            jeton = self._jeton(JETONS[module])
            return self._appeler(
                self._signer({"action": module, **parametres, "token": jeton}), post=True
            )

        try:
            reponse = self._avec_session(publier)
        except ErreurApi as e:
            if e.code != "badtoken":  # refusé avant toute publication : sans risque
                raise
            self._jetons.clear()
            reponse = publier()
        if module == "edit" and reponse.get("edit", {}).get("result") != "Success":
            raise ErreurApi("Wikipédia a refusé la modification (filtre ou captcha)", "refus")
        return reponse

    def _jeton(self, genre):
        if genre not in self._jetons:
            reponse = self._appeler(
                self._signer({"action": "query", "meta": "tokens", "type": genre})
            )
            self._jetons[genre] = reponse["query"]["tokens"][genre + "token"]
        return self._jetons[genre]

    def _signer(self, parametres):
        """Fait refuser la requête si la session n'est plus celle du compte."""
        return {**parametres, "assertuser": self.utilisateur} if self.connecte else parametres

    def _avec_session(self, requete):
        try:
            return requete()
        except ErreurApi as e:
            if e.code not in SESSION_PERDUE:
                raise
            if not self._identifiants:
                self.connecte = False
                raise ErreurApi("Ta session a expiré, reconnecte-toi", "session") from e
        self._reconnecter()
        return requete()

    def _appeler(self, parametres, post=False, fond=False):
        parametres = {
            "format": "json",
            "formatversion": "2",
            "errorformat": "plaintext",
            "errorlang": "fr",
            **parametres,
        }
        corps = urllib.parse.urlencode(parametres)
        if post:
            requete = urllib.request.Request(API, data=corps.encode())
        else:
            requete = urllib.request.Request(API + "?" + corps)
        reponse = self._envoyer(requete, fond, self.limiteur)
        if "errors" in reponse:
            erreur = reponse["errors"][0]
            code = erreur.get("code", "")
            raise ErreurApi((erreur.get("text") or code or "Erreur inconnue").rstrip("."), code)
        return reponse

    def score_revocation(self, revid):
        """Probabilité, entre 0 et 1, que la version soit révoquée."""
        corps = json.dumps({"rev_id": revid, "lang": "fr"}).encode()
        requete = urllib.request.Request(
            LIFTWING, data=corps, headers={"Content-Type": "application/json"}
        )
        reponse = self._envoyer(requete, True, self._limiteur_scores)
        try:
            return float(reponse["output"]["probabilities"]["true"])
        except (KeyError, TypeError, ValueError) as e:
            raise ErreurApi("Réponse inattendue de Lift Wing") from e

    def _envoyer(self, requete, fond, limiteur):
        attente = limiteur.reserver(fond)
        if attente:
            raise LimiteAtteinte(
                f"Limite de requêtes atteinte, reprise dans {attente:.0f} s", attente
            )
        requete.add_header("User-Agent", self._agent)
        requete.add_header("Accept-Encoding", "gzip")
        try:
            with self._session.open(requete, timeout=30) as r:
                contenu = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    contenu = gzip.decompress(contenu)
            donnees = json.loads(contenu)
        except urllib.error.HTTPError as e:
            e.close()
            if e.code in (429, 503):
                delai = e.headers.get("Retry-After", "")
                secondes = min(max(int(delai), 5), 600) if delai.isdigit() else 30
                limiteur.suspendre(secondes)
                raise LimiteAtteinte(
                    f"Wikimedia demande de ralentir, reprise dans {secondes} s", secondes
                ) from e
            raise ErreurApi(f"Le serveur a répondu HTTP {e.code}") from e
        except (OSError, EOFError) as e:
            if requete.data and requete.full_url == API:
                raise ErreurApi("Réponse perdue, vérifie l'historique de la page") from e
            raise ErreurApi("Connexion impossible à Wikimedia") from e
        except ValueError as e:
            raise ErreurApi("Réponse illisible du serveur") from e
        if not isinstance(donnees, dict):
            raise ErreurApi("Réponse inattendue du serveur")
        return donnees
