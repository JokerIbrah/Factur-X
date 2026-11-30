"""Outils simples pour lire une facture Factur-X."""
import re
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from defusedxml.ElementTree import fromstring

ACTION = "generer"
MODELE = "modeles/minimum.xml"
DOSSIER_SORTIE = "sortie/"
# Les valeurs de test 
VALEURS = {
    "PROFIL": "urn:factur-x.eu:1p0:minimum",
    "NUMERO_FACTURE": "FA-TEST-001",
    "TYPE_DOCUMENT": "380",           # 380 = facture, 381 = avoir
    "DATE_FACTURE": "20261130",       # format AAAAMMJJ
    "VENDEUR_NOM": "Vendeur Fictif SARL",
    "VENDEUR_SIREN": "123456789",
    "VENDEUR_PAYS": "FR",
    "VENDEUR_TVA": "FR12123456789",
    "ACHETEUR_NOM": "Acheteur Fictif SAS",
    "ACHETEUR_SIREN": "987654321",
    "DEVISE": "EUR",
    "TOTAL_HT": "100.00",
    "TOTAL_TVA": "20.00",
    "TOTAL_TTC": "120.00",
    "RESTE_A_PAYER": "120.00",
}
DOSSIER_SCRIPT = Path(__file__).resolve().parent
NS = {
	"rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
	"ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
	"udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
}

CHEMINS = {
	"profil": "rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID",
	"numero": "rsm:ExchangedDocument/ram:ID",
	"date": "rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString",
	"devise": "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement/ram:InvoiceCurrencyCode",
	"total_ttc": "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
	             "/ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:GrandTotalAmount",
}

# ---------- LECTURE ----------
def lire_facture_xml(xml: bytes | str) -> dict[str, Any]:
	"""Analyse le XML Factur-X avec un parseur protégé contre les entités XML."""
	root = fromstring(xml)

	def valeur(chemin: str) -> str | None:
		texte = root.findtext(chemin, namespaces=NS)
		return texte.strip() or None if texte else None

	return {cle: valeur(chemin) for cle, chemin in CHEMINS.items()}


def lire_facture_pdf(chemin: str | Path) -> dict[str, Any]:
	"""Extrait et analyse le XML intégré à un PDF Factur-X."""
	try:
		from facturx import get_xml_from_pdf
	except ImportError as exc:
		raise RuntimeError("Dépendances requises : pip install factur-x defusedxml") from exc

	_nom, xml = get_xml_from_pdf(str(chemin))
	if not xml:
		raise ValueError("Le PDF ne contient pas de XML Factur-X lisible.")
	return lire_facture_xml(xml)
def lire_facture(chemin: Path) -> dict[str, Any]:
    """Choisit la bonne lecture selon que le fichier est un .pdf ou un .xml."""
    if chemin.suffix.lower() == ".pdf":
        return lire_facture_pdf(chemin)
    return lire_facture_xml(chemin.read_bytes())


def trouver_fichiers() -> list[Path]:
    """Renvoie le fichier choisi, ou tous les .xml/.pdf du dossier."""
    if FICHIER:
        return [DOSSIER_SCRIPT / FICHIER]

    dossier = DOSSIER_SCRIPT / DOSSIER
    if not dossier.is_dir():
        print(f"Dossier introuvable : {dossier}")
        return []
    return sorted(p for p in dossier.iterdir() if p.suffix.lower() in (".xml", ".pdf"))


def lancer_lecture() -> None:
    fichiers = trouver_fichiers()
    if not fichiers:
        print("Aucune facture à lire.")
        return

    for fichier in fichiers:
        print(f"\n--- {fichier.name} ---")
        try:
            infos = lire_facture(fichier)
        except Exception as exc:
            print(f"  [ERREUR] {exc}")
            continue
        for cle, val in infos.items():
            print(f"  {cle:<10} : {val if val is not None else '(vide)'}")


# ---------- GÉNÉRATION ----------

def remplir_modele(modele: str, valeurs: dict[str, str]) -> str:
    """Remplace chaque {{CLE}} du modèle par sa valeur."""
    for cle, val in valeurs.items():
        # escape() évite qu'un "&" dans un nom casse le XML
        modele = modele.replace("{{" + cle + "}}", escape(str(val), {'"': "&quot;"}))

    restants = re.findall(r"\{\{(\w+)\}\}", modele)
    if restants:
        raise ValueError(f"Champs non remplis : {', '.join(sorted(set(restants)))}")
    return modele


def creer_pdf_lisible(valeurs: dict[str, str], chemin: Path) -> None:
    """Crée la partie visible de la facture (ce que l'humain lit)."""
    from fpdf import FPDF

    d = valeurs["DATE_FACTURE"]
    date_lisible = f"{d[6:8]}/{d[4:6]}/{d[0:4]}"
    devise = valeurs["DEVISE"]

    pdf = FPDF()
    pdf.add_page()

    def ligne(texte: str, taille: int = 11, gras: bool = False, hauteur: int = 7) -> None:
        pdf.set_font("Helvetica", "B" if gras else "", taille)
        pdf.cell(0, hauteur, texte, new_x="LMARGIN", new_y="NEXT")

    ligne("FACTURE", 18, True, 12)
    ligne(f"Numéro : {valeurs['NUMERO_FACTURE']}")
    ligne(f"Date : {date_lisible}")
    pdf.ln(6)

    ligne("Vendeur", gras=True)
    ligne(valeurs["VENDEUR_NOM"])
    ligne(f"SIREN : {valeurs['VENDEUR_SIREN']}  -  TVA : {valeurs['VENDEUR_TVA']}")
    pdf.ln(4)

    ligne("Acheteur", gras=True)
    ligne(valeurs["ACHETEUR_NOM"])
    ligne(f"SIREN : {valeurs['ACHETEUR_SIREN']}")
    pdf.ln(8)

    ligne(f"Total HT : {valeurs['TOTAL_HT']} {devise}")
    ligne(f"TVA : {valeurs['TOTAL_TVA']} {devise}")
    ligne(f"Total TTC : {valeurs['TOTAL_TTC']} {devise}", 12, True)

    pdf.output(str(chemin))


def lancer_generation() -> None:
    """1. remplit le XML  2. crée le PDF  3. cache le XML dans le PDF."""
    from facturx import generate_from_file

    modele = (DOSSIER_SCRIPT / MODELE).read_text(encoding="utf-8")
    xml = remplir_modele(modele, VALEURS).encode("utf-8")
    lire_facture_xml(xml)  # vérifie que le XML est bien formé

    dossier = DOSSIER_SCRIPT / DOSSIER_SORTIE
    dossier.mkdir(exist_ok=True)
    nom_sur = re.sub(r"[^A-Za-z0-9_-]", "_", VALEURS["NUMERO_FACTURE"])
    sortie = dossier / f"facture_{nom_sur}.pdf"

    creer_pdf_lisible(VALEURS, sortie)
    generate_from_file(str(sortie), xml)

    print(f"Facture générée : {sortie}")


# ---------- DÉMARRAGE ----------

def main() -> None:
    try:
        if ACTION == "generer":
            lancer_generation()
        else:
            lancer_lecture()
    except Exception as exc:
        print(f"[ERREUR] {exc}")


if __name__ == "__main__":
    main()