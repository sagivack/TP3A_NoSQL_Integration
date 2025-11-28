#Prérequis : Assurez-vous que les bibliothèques pymongo, neo4j-driver et psycopg2-binary (ou mysql-connector-python) sont installées.

# analyse_integree.py
from pymongo import MongoClient
from neo4j import GraphDatabase
import psycopg2  # Utilisez 'mysql.connector' si vous êtes sur MySQL
from pprint import pprint

# --- ⚠️ CONFIGURATION : REMPLACEZ CES VALEURS PAR VOS VRAIS IDENTIFIANTS ---
NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "VOTRE_MOT_DE_PASSE_NEO4J" 

MONGO_URI = "mongodb://localhost:27017/"
MONGO_DB_NAME = "GoFinance_Documents"

# Configuration SQL (Exemple PostgreSQL)
SQL_DB = "votre_base_relationnelle"
SQL_USER = "votre_utilisateur_sql"
SQL_PASSWORD = "votre_mot_de_passe_sql"
SQL_HOST = "localhost"


# --- CONNEXION ---

def connecter_bases():
    """Établit et retourne les connexions aux trois bases."""
    contrats_collection, neo4j_driver, sql_conn = None, None, None
    try:
        # 1. MongoDB
        mongo_client = MongoClient(MONGO_URI)
        contrats_collection = mongo_client[MONGO_DB_NAME].Contrats
        print("✅ Connexion MongoDB réussie.")
        
        # 2. Neo4j
        neo4j_driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        neo4j_driver.verify_connectivity()
        print("✅ Connexion Neo4j réussie.")
        
        # 3. SQL (PostgreSQL)
        sql_conn = psycopg2.connect(
            dbname=SQL_DB, user=SQL_USER, password=SQL_PASSWORD, host=SQL_HOST
        )
        print("✅ Connexion SQL réussie.")
        
        return contrats_collection, neo4j_driver, sql_conn
    except Exception as e:
        print(f"❌ Échec de la connexion aux bases. Vérifiez les identifiants/services : {e}")
        return None, None, None

# --- ANALYSE D'INTÉGRATION (PARTIE 3) ---

def analyse_client_integree(client_nas_cible, contrats_collection, neo4j_driver, sql_conn):
    """
    Exemple d'analyse complexe (Partie 3) : 
    1. Trouve le contrat (MongoDB).
    2. Utilise la réf. produit pour trouver le vendeur (Neo4j).
    3. Utilise la réf. compte SQL pour trouver le solde (SQL).
    """
    
    print(f"\n--- Démarrage de l'analyse intégrée pour le client : {client_nas_cible} ---")

    # 1. Requête MongoDB : Trouver le contrat du client
    contrat = contrats_collection.find_one({"client_ref.nas_client": client_nas_cible})
    
    if not contrat:
        print(f"❌ Échec : Aucun contrat trouvé pour {client_nas_cible} dans MongoDB.")
        return

    print("✅ Étape 1: Contrat trouvé dans MongoDB. Données clés :")
    print(f"   Contrat ID: {contrat['id_document']}, Type: {contrat['type_contrat']}, Taux: {contrat['clauses_contrat']['taux_interet']}")
    
    # Références pour les jointures NoSQL/SQL
    vendeur_nas = contrat['vendeur_ref']['nas_vendeur']
    id_compte_sql = contrat['produit_ref']['id_compte_sql']

    # 2. Requête Neo4j : Trouver le vendeur du contrat et son réseau d'amis
    print("\n✅ Étape 2: Interrogation du Réseau (Neo4j)")
    
    def get_vendeur_et_reseau(tx, vendeur_nas, client_nas):
        # Trouver le nom du vendeur
        vendeur_query = "MATCH (v:Vendeur {nas: $vendeur_nas}) RETURN v.name AS vendeur_nom"
        vendeur_result = tx.run(vendeur_query, vendeur_nas=vendeur_nas).single()
        
        # Trouver les amis du client (réseau social - PARTIE MARKETING)
        reseau_query = """
        MATCH (c:Client {nas: $client_nas})-[:AMIS_AVEC]->(f:Client)
        RETURN count(f) AS nombre_amis
        """
        reseau_result = tx.run(reseau_query, client_nas=client_nas).single()
        
        return vendeur_result, reseau_result

    with neo4j_driver.session() as session:
        vendeur_info, reseau_info = session.execute_read(get_vendeur_et_reseau, vendeur_nas, client_nas_cible)
        
        if vendeur_info and reseau_info:
            print(f"   Vendeur du Contrat : {vendeur_info['vendeur_nom']} ({vendeur_nas})")
            print(f"   Analyse Réseau : Ce client est ami avec {reseau_info['nombre_amis']} personne(s) dans le réseau marketing.")

    # 3. Requête SQL : Obtenir des données relationnelles complémentaires (Solde/Date)
    print("\n✅ Étape 3: Jointure à la base SQL")
    sql_cursor = sql_conn.cursor()
    # Requête SQL hypothétique sur votre table Comptes
    try:
        sql_cursor.execute(f"SELECT solde, date_ouverture FROM Comptes WHERE id_compte = '{id_compte_sql}'")
        sql_result = sql_cursor.fetchone()
        
        if sql_result:
            print(f"   Détails SQL du compte {id_compte_sql}: Solde actuel: {sql_result[0]}, Ouvert depuis: {sql_result[1]}")
        else:
             print(f"   ⚠️ Attention : Aucun enregistrement trouvé pour le compte SQL {id_compte_sql}. (Vérifiez le schéma SQL).")

    except Exception as e:
        print(f"   ❌ Erreur lors de la requête SQL (Problème de connexion ou de schéma) : {e}")
    finally:
        sql_cursor.close()

if __name__ == "__main__":
    # Client cible qui a un contrat (nous utilisons CLI008 car il existe dans les 10)
    CLIENT_A_ANALYSER = 'CLI008' 
    
    contrats, neo4j, sql = connecter_bases()
    
    if contrats and neo4j and sql:
        analyse_client_integree(CLIENT_A_ANALYSER, contrats, neo4j, sql) 

        # Fermeture des connexions à la fin du programme
        neo4j.close()
        # Fermeture de la connexion MongoDB n'est pas nécessaire pour MongoClient
        sql.close()
        print("\n🏁 Analyse Complète. Fermeture des connexions SQL et Neo4j.")