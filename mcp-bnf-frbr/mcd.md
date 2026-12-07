# MCD — Univers bibliographique BnF (data.bnf.fr)

Modèle conceptuel de données (Merise) du modèle **FRBR / IFLA LRM** tel qu'il est exposé
par la BnF sur **data.bnf.fr** (RDF) et via son API SRU publique (catalogue.bnf.fr).

Sources officielles : https://data.bnf.fr/semanticweb · https://data.bnf.fr/en/opendata ·
https://www.bnf.fr/fr/modeles-frbr-frad-et-frsad · ontologie bnf-onto : https://data.bnf.fr/ontology

Convention Merise : la cardinalité écrite à côté d'une entité E = nombre d'occurrences de E
associées à **une** occurrence de l'autre entité de l'association.

---

## 1. Entités et attributs

### E_OEUVRE (Work — `frbr-rda:Work`)
| Attribut | Description | Équivalent RDF data.bnf.fr |
|---|---|---|
| id_ark (PK) | Identifiant pérenne BnF | IRI `http://data.bnf.fr/ark:/11248/cb…` |
| rdf_type | Classe RDF | `frbr-rda:Work` |
| titre | Titre de l'œuvre | `dcterms:title`, `rdfs:label` |
| date_creation | Date de création | `dcterms:date` |
| langue_oeuvre | Langue originale | `dcterms:language` (iso639-2) |
| description | Résumé / note | `dcterms:description`, `bnf-onto:description` |
| forme_genre | Forme / genre | `bnf-onto:genreForm`, `schema:genre` |

### E_EXPRESSION (`frbr-rda:Expression`)
| Attribut | Description | RDF |
|---|---|---|
| id_ark (PK) | ARK de l'expression | IRI + suffixe `#Expression` |
| langue | Langue de l'expression | `dcterms:language` |
| titre_expression | Titre propre de la version | `dcterms:title` |
| note | Note sur la version | `skos:note` |

### E_MANIFESTATION (édition — `frbr-rda:Manifestation`, `bibo:Document`)
| Attribut | Description | RDF |
|---|---|---|
| id_ark (PK) | ARK de l'édition | IRI `…cb…` (niveau manifestation) |
| titre_propre | Titre de l'édition | `dcterms:title` |
| isbn / issn | Identifiants commerciaux | `bibo:isbn13`, `bibo:issn` |
| collection | Collection éditoriale | `bibo:series` |
| format | Format physique / numérique | `dcterms:format` |
| nb_pages | Pagination | `bibo:numPages` |
| prix | Prix | `prism:price` |

### E_EXEMPLAIRE (Item — `frbr-rda:Item`)
| Attribut | Description |
|---|---|
| id_exemplaire (PK) | Cote / exemplaire |
| localisation | Salle, magasin, carton |
| etat | État du document |
| date_acquisition | Date d'entrée dans les collections |

### E_AGENT (Personne `foaf:Person`, Organisation `foaf:Organization`, Famille, Collectivité)
| Attribut | Description | RDF |
|---|---|---|
| id_ark (PK) | ARK autorité | IRI `…cb…#about` |
| type_agent | Personne / Organisation / Famille / Collectivité | `rdf:type foaf:Person / foaf:Organization` |
| nom, prenom | Nom | `foaf:name`, `foaf:familyName`, `foaf:givenName` |
| date_naissance, date_mort | Dates | `bio:birth`, `bio:death`, `dcterms:date` |
| biographie | Note biographique | `bio:biography` |
| roles | Rôles (auteur, traducteur, éditeur…) | `marcrel:*`, dépôt Intermarc |

### E_CONCEPT (sujet — `skos:Concept`, Rameau)
| Attribut | Description | RDF |
|---|---|---|
| id_ark (PK) | ARK du concept | IRI `…cb…` (notice Rameau) |
| libelle | Vedette | `skos:prefLabel` |
| type_concept | Rameau / genre / forme | `skos:Concept` |
| broader / narrower | Hiérarchie | `skos:broader`, `skos:narrower` |

### E_LIEU (`geo:` / GeoNames)
| Attribut | Description |
|---|---|
| id_lieu (PK) | Identifiant GeoNames |
| nom_lieu, pays | Libellé |
| lat, lon | Coordonnées |

### E_DATE (laps de temps — `oql-time`)
| Attribut | Description |
|---|---|
| id_date (PK) | Identifiant |
| valeur | Date / période |
| type_date | oql-time (properInterval…) |

### E_DOCUMENT_NUMERIQUE (ressource Gallica)
| Attribut | Description | RDF |
|---|---|---|
| id_ark_gallica (PK) | ARK Gallica | `gallica.bnf.fr/ark:/12148/…` |
| titre_doc | Titre du document numérique | `dcterms:title` |
| type_doc | Texte / image / périodique… | `bnf-onto:*`, `bibo:periodical` |
| url_iiif | Manifeste IIIF | `iiif:*` |
| url_ocr | Lien plein texte OCR | Gallica |

### E_SPECTACLE (`bnf-onto:Spectacle`)
| Attribut | Description |
|---|---|
| id_ark (PK) | ARK |
| titre, date, lieu | Caractéristiques |

---

## 2. Associations (Merise)

| Association | Entités et cardinalités | Signification | Propriété RDF |
|---|---|---|---|
| REALISE | EXPRESSION **(1,1)** — OEUVRE **(1,n)** | Une expression réalise exactement 1 œuvre ; une œuvre est réalisée par 1..n expressions | `rdarelationships:expressionOfWork` / `workExpressed` |
| MANIFESTE | MANIFESTATION **(1,1)** — EXPRESSION **(0,n)** | Une manifestation manifeste exactement 1 expression | `rdarelationships:expressionManifested` / `manifestationOfExpression` |
| EXEMPLAIRE | EXEMPLAIRE **(1,1)** — MANIFESTATION **(0,n)** | Un exemplaire est un exemplaire d'une seule manifestation | `frbr:exemplar` / `exemplarOf` |
| CREE | OEUVRE **(0,n)** — AGENT **(0,n)** + rôle | Un agent crée 0..n œuvres (auteur, compositeur, réalisateur…) | `marcrel:aut`, `rdarelationships:*` |
| CONTRIBUE | EXPRESSION **(0,n)** — AGENT **(0,n)** + rôle | Traducteur, préfacier, librettiste… au niveau expression | `marcrel:trl`, `marcrel:prf`… |
| A_POUR_EDITEUR | MANIFESTATION **(0,1)** — AGENT **(0,n)** | Une manifestation a au plus 1 éditeur ; un éditeur édite 0..n manifestations | `rdagroup1elements:publisher` |
| A_POUR_SUJET | MANIFESTATION **(0,n)** — CONCEPT **(0,n)** | Indexation matière | `dcterms:subject` |
| A_POUR_GENRE | OEUVRE **(0,n)** — CONCEPT **(0,n)** | Forme/genre de l'œuvre | `bnf-onto:genreForm` |
| SITUE_A | MANIFESTATION **(0,1)** — LIEU **(0,n)** | Lieu de publication | `rdagroup1elements:placeOfPublication` |
| PUBLIE_LE | MANIFESTATION **(0,1)** — DATE **(0,n)** | Date de publication | `dcterms:issued`, `prism:publicationDate` |
| NUMERISE_DANS | DOCUMENT_NUMERIQUE **(0,n)** — EXEMPLAIRE **(0,1)** | Version numérique Gallica d'un exemplaire | `rdarelationships:electronicReproduction` |

---

## 3. Diagramme ER (Mermaid)

```mermaid
erDiagram
    OEUVRE ||--o{ EXPRESSION : "est realisee a travers"
    EXPRESSION ||--o{ MANIFESTATION : "est manifestee en"
    MANIFESTATION ||--o{ EXEMPLAIRE : "est exemplifiee par"
    AGENT }o--o{ OEUVRE : "cree"
    AGENT }o--o{ EXPRESSION : "contribue a"
    MANIFESTATION }o--|| AGENT : "a pour editeur"
    MANIFESTATION }o--o{ CONCEPT : "a pour sujet"
    OEUVRE }o--o{ CONCEPT : "a pour genre/forme"
    MANIFESTATION }o--|| LIEU : "publiee a"
    MANIFESTATION }o--|| DATE_PUBLICATION : "publiee le"
    EXEMPLAIRE ||--o{ DOCUMENT_NUMERIQUE : "numerise dans"

    OEUVRE {
        string id_ark PK
        string rdf_type
        string titre
        date date_creation
        string langue
    }
    EXPRESSION {
        string id_ark PK
        string langue
        string titre_expression
    }
    MANIFESTATION {
        string id_ark PK
        string titre_propre
        string isbn
        string collection
        string format
    }
    EXEMPLAIRE {
        string id_exemplaire PK
        string localisation
        string etat
    }
    AGENT {
        string id_ark PK
        string type_agent
        string nom
        string prenom
        date date_naissance
        date date_mort
    }
    CONCEPT {
        string id_ark PK
        string libelle
        string type_concept
    }
    LIEU {
        string id_lieu PK
        string nom_lieu
        string pays
    }
    DATE_PUBLICATION {
        string id_date PK
        date valeur
    }
    DOCUMENT_NUMERIQUE {
        string id_ark_gallica PK
        string titre_doc
        string url_iiif
    }
```

---

## 4. Notes d'implémentation (data.bnf.fr)

- Niveau **Œuvre** : pages HTML + RDF ; `rdf:type frbr-rda:Work`.
- Niveau **Expression** : visible uniquement en RDF (IRI + suffixe `#Expression`).
- Niveau **Manifestation** : titre propre, éditeur, lieu, date, ISBN (`bibo:isbn13`), lien Gallica.
- Niveau **Exemplaire** : seulement via la version numérique Gallica (`electronicReproduction`).
- **Agents** : `foaf:Person` / `foaf:Organization` (IRI + `#about`) ; rôles au niveau œuvre (auteur)
  ou expression (contributeur).
- **Sujets** : `skos:Concept` (Rameau), propriété `dcterms:subject`.
- Requêtes : SPARQL sur https://data.bnf.fr/sparql ; API SRU publique :
  `https://catalogue.bnf.fr/api/SRU?version=1.2&operation=searchRetrieve&query=…` (aucune authentification).
- Depuis 2026, la BnF migre vers **IFLA LRM / RDA-FR** (Intermarc-NG, Unimarc ER) : le MCD ci-dessus
  reste valable, les cardinalités « cœur » (Œuvre→Expression→Manifestation→Exemplaire) étant
  celles du LRM (`res` / `nomen`).
