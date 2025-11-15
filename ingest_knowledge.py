"""
EDG M'MALI - Ingestion Base de Connaissances
Vectorise et indexe la base de données pour RAG
"""

import pandas as pd
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from tqdm import tqdm
import os
from pathlib import Path

class KnowledgeBaseIngestion:
    def __init__(
        self,
        csv_path: str = "edg_knowledge_base.csv",
        model_name: str = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
        persist_directory: str = "./chroma_db"
    ):
        """
        Initialise le système d'ingestion
        
        Args:
            csv_path: Chemin vers le fichier CSV
            model_name: Modèle de vectorisation (supporte français)
            persist_directory: Dossier de persistance ChromaDB
        """
        self.csv_path = csv_path
        self.persist_directory = persist_directory
        
        print("🔄 Chargement du modèle de vectorisation...")
        self.model = SentenceTransformer(model_name)
        print(f"✅ Modèle chargé: {model_name}")
        
        print("🔄 Initialisation ChromaDB...")
        self.client = chromadb.PersistentClient(path=persist_directory)
        
        # Créer ou récupérer la collection
        try:
            self.collection = self.client.get_collection(name="edg_knowledge")
            print("✅ Collection existante chargée")
        except:
            self.collection = self.client.create_collection(
                name="edg_knowledge",
                metadata={"hnsw:space": "cosine"}
            )
            print("✅ Nouvelle collection créée")
    
    def load_data(self) -> pd.DataFrame:
        """Charge les données depuis le CSV"""
        print(f"\n📂 Chargement des données: {self.csv_path}")
        
        if not os.path.exists(self.csv_path):
            raise FileNotFoundError(f"❌ Fichier introuvable: {self.csv_path}")
        
        df = pd.read_csv(self.csv_path)
        print(f"✅ {len(df)} entrées chargées")
        print(f"   Colonnes: {', '.join(df.columns.tolist())}")
        
        return df
    
    def prepare_documents(self, df: pd.DataFrame) -> list:
        """Prépare les documents pour vectorisation"""
        print("\n🔧 Préparation des documents...")
        
        documents = []
        metadatas = []
        ids = []
        
        for idx, row in df.iterrows():
            # Créer un document riche pour meilleure recherche
            doc_text = f"""
            Question: {row['question']}
            Réponse: {row['reponse']}
            Catégorie: {row['categorie']}
            Sous-catégorie: {row['sous_categorie']}
            Mots-clés: {row['mots_cles']}
            """.strip()
            
            documents.append(doc_text)
            
            # Métadonnées pour filtrage
            metadatas.append({
                "categorie": row['categorie'],
                "sous_categorie": row['sous_categorie'],
                "question": row['question'],
                "reponse": row['reponse'],
                "mots_cles": row['mots_cles'],
                "priorite": int(row['priorite'])
            })
            
            ids.append(f"doc_{idx}")
        
        print(f"✅ {len(documents)} documents préparés")
        return documents, metadatas, ids
    
    def vectorize_and_store(self, documents: list, metadatas: list, ids: list):
        """Vectorise et stocke dans ChromaDB"""
        print("\n🧮 Vectorisation des documents...")
        
        # Vider la collection existante
        try:
            self.collection.delete(where={})
            print("✅ Collection nettoyée")
        except:
            pass
        
        # Vectorisation par batch
        batch_size = 32
        for i in tqdm(range(0, len(documents), batch_size), desc="Vectorisation"):
            batch_docs = documents[i:i+batch_size]
            batch_meta = metadatas[i:i+batch_size]
            batch_ids = ids[i:i+batch_size]
            
            # Vectoriser
            embeddings = self.model.encode(batch_docs, show_progress_bar=False)
            
            # Stocker
            self.collection.add(
                documents=batch_docs,
                embeddings=embeddings.tolist(),
                metadatas=batch_meta,
                ids=batch_ids
            )
        
        print(f"✅ {len(documents)} documents vectorisés et stockés")
    
    def verify_ingestion(self):
        """Vérifie que l'ingestion a réussi"""
        print("\n🔍 Vérification de l'ingestion...")
        
        count = self.collection.count()
        print(f"✅ Nombre de documents dans la base: {count}")
        
        # Test de recherche
        test_query = "Comment payer ma facture?"
        print(f"\n🧪 Test de recherche: '{test_query}'")
        
        query_embedding = self.model.encode([test_query])
        results = self.collection.query(
            query_embeddings=query_embedding.tolist(),
            n_results=3
        )
        
        if results['documents']:
            print("✅ Recherche fonctionnelle!")
            print(f"   Top résultat: {results['metadatas'][0][0]['question']}")
        else:
            print("⚠️  Aucun résultat trouvé")
    
    def run(self):
        """Exécute le pipeline complet d'ingestion"""
        print("="*70)
        print("🚀 EDG M'MALI - INGESTION BASE DE CONNAISSANCES")
        print("="*70)
        
        try:
            # 1. Charger données
            df = self.load_data()
            
            # 2. Préparer documents
            documents, metadatas, ids = self.prepare_documents(df)
            
            # 3. Vectoriser et stocker
            self.vectorize_and_store(documents, metadatas, ids)
            
            # 4. Vérifier
            self.verify_ingestion()
            
            print("\n" + "="*70)
            print("✅ INGESTION TERMINÉE AVEC SUCCÈS!")
            print("="*70)
            print(f"📁 Base vectorielle: {self.persist_directory}")
            print(f"📊 Documents indexés: {self.collection.count()}")
            print("\n💡 Vous pouvez maintenant lancer le backend!")
            
        except Exception as e:
            print(f"\n❌ ERREUR: {e}")
            raise

def main():
    """Point d'entrée principal"""
    ingestion = KnowledgeBaseIngestion()
    ingestion.run()

if __name__ == "__main__":
    main()
