# """
# EDG M'MALI - Backend Production OPTIMISÉ
# Corrections: Intent classification, Cache, Performance
# """

# from fastapi import FastAPI, File, UploadFile, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.responses import FileResponse
# from pydantic import BaseModel
# from typing import Optional, List, Dict
# import os
# import time
# import uuid
# from pathlib import Path
# from dotenv import load_dotenv
# import chromadb
# from sentence_transformers import SentenceTransformer
# from cachetools import TTLCache
# import logging
# from groq import Groq
# from datetime import datetime

# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# logger = logging.getLogger(__name__)

# load_dotenv()

# GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
# CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
# MODEL_NAME = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

# # Analytics storage
# analytics_data = {
#     "conversations": [],
#     "intents": {},
#     "response_times": []
# }

# def track_conversation(user_id: str, message: str, response: str, intent: str, time_ms: float):
#     """Track conversation for analytics"""
#     analytics_data["conversations"].append({
#         "timestamp": datetime.now().isoformat(),
#         "user_id": user_id,
#         "message": message,
#         "response": response,
#         "intent": intent,
#         "time_ms": time_ms
#     })
    
#     if len(analytics_data["conversations"]) > 1000:
#         analytics_data["conversations"] = analytics_data["conversations"][-1000:]
    
#     analytics_data["intents"][intent] = analytics_data["intents"].get(intent, 0) + 1
#     analytics_data["response_times"].append(time_ms)
    
#     if len(analytics_data["response_times"]) > 100:
#         analytics_data["response_times"] = analytics_data["response_times"][-100:]

# # ====================
# # RAG SERVICE
# # ====================

# class RAGService:
#     def __init__(self, chroma_path: str = CHROMA_PATH, model_name: str = MODEL_NAME):
#         logger.info("🔄 Initialisation RAG...")
#         self.model = SentenceTransformer(model_name)
        
#         try:
#             self.client = chromadb.PersistentClient(path=chroma_path)
#             self.collection = self.client.get_collection(name="edg_knowledge")
#             logger.info(f"✅ RAG: {self.collection.count()} documents")
#         except Exception as e:
#             logger.error(f"❌ RAG error: {e}")
#             self.collection = None
    
#     def retrieve(self, query: str, n_results: int = 3) -> List[Dict]:
#         if not self.collection:
#             return []
        
#         try:
#             query_embedding = self.model.encode([query])
#             results = self.collection.query(query_embeddings=query_embedding.tolist(), n_results=n_results)
            
#             docs = []
#             if results['metadatas']:
#                 for i in range(len(results['metadatas'][0])):
#                     docs.append({
#                         "question": results['metadatas'][0][i]['question'],
#                         "reponse": results['metadatas'][0][i]['reponse'],
#                         "categorie": results['metadatas'][0][i]['categorie']
#                     })
            
#             return docs
#         except Exception as e:
#             logger.error(f"❌ RAG error: {e}")
#             return []
    
#     def get_context(self, query: str, max_length: int = 1200) -> str:
#         docs = self.retrieve(query, n_results=2)  # Réduit à 2 pour performance
        
#         if not docs:
#             return "Aucun contexte."
        
#         context = []
#         current_len = 0
        
#         for doc in docs:
#             text = f"Q: {doc['question']}\nR: {doc['reponse'][:400]}\n"  # Limite longueur réponse
#             if current_len + len(text) < max_length:
#                 context.append(text)
#                 current_len += len(text)
        
#         return "\n".join(context)

# # ====================
# # LLM SERVICE OPTIMISÉ
# # ====================

# class LLMService:
#     def __init__(self, api_key: str = GROQ_API_KEY):
#         self.api_key = api_key
#         self.client = Groq(api_key=self.api_key) if self.api_key else None
#         self.cache = TTLCache(maxsize=2000, ttl=7200)  # Cache 2h, plus large
    
#     def generate(self, query: str, context: str, temperature: float = 0.5, max_tokens: int = 400) -> Optional[str]:
#         if not self.client:
#             return None
        
#         cache_key = query.lower().strip().replace("?", "").replace("!", "")[:80]
        
#         if cache_key in self.cache:
#             logger.info("⚡ Cache HIT")
#             return self.cache[cache_key]
        
#         try:
#             system_prompt = """Tu es M'Mali, assistant EDG Guinée.
# Réponds en 2-3 phrases courtes, claires, professionnelles.
# Utilise le contexte fourni. Si info manquante: "Appelez le 117"."""

#             user_prompt = f"""Contexte:\n{context}\n\nQuestion: {query}\n\nRéponse courte:"""

#             response = self.client.chat.completions.create(
#                 model="llama-3.3-70b-versatile",
#                 messages=[
#                     {"role": "system", "content": system_prompt},
#                     {"role": "user", "content": user_prompt}
#                 ],
#                 temperature=temperature,
#                 max_tokens=max_tokens,
#                 top_p=0.9  # Ajout pour cohérence
#             )
            
#             result = response.choices[0].message.content.strip()
#             self.cache[cache_key] = result
            
#             logger.info(f"✅ LLM: {len(result)} chars")
#             return result
                
#         except Exception as e:
#             logger.error(f"❌ LLM error: {e}")
#             return None

# # ====================
# # INTENT CLASSIFIER CORRIGÉ
# # ====================

# class IntentClassifier:
#     INTENT_KEYWORDS = {
#         "paiement": ["payer", "paiement", "orange money", "mtn", "moov", "régler", "verser"],
#         "facturation": ["comprendre facture", "expliquer facture", "tranche tarifaire", "tarif", "kWh"],
#         "panne": ["panne", "courant", "coupure", "électricité", "délestage"],
#         "abonnement": ["abonnement", "souscrire", "nouveau", "contrat", "résilier"],
#         "economie": ["économiser", "réduire consommation", "LED", "baisser facture"],
#         "contact": ["numéro", "téléphone", "agence", "adresse", "où trouver"]
#     }
    
#     def __init__(self):
#         self.cache = TTLCache(maxsize=1000, ttl=7200)
    
#     def classify(self, text: str) -> str:
#         text_clean = text.lower().strip()
        
#         if text_clean in self.cache:
#             return self.cache[text_clean]
        
#         if "payer" in text_clean and "facture" in text_clean:
#             self.cache[text_clean] = "paiement"
#             return "paiement"
        
#         if "courant" in text_clean or ("plus" in text_clean and "électricité" in text_clean):
#             self.cache[text_clean] = "panne"
#             return "panne"
        
#         if any(w in text_clean for w in ["numéro", "téléphone", "agence"]):
#             self.cache[text_clean] = "contact"
#             return "contact"
        
#         scores = {}
#         for intent, keywords in self.INTENT_KEYWORDS.items():
#             score = sum(3 if kw in text_clean else 0 for kw in keywords)
#             if score > 0:
#                 scores[intent] = score
        
#         intent = max(scores, key=scores.get) if scores else "general"
#         self.cache[text_clean] = intent
#         return intent

# # ====================
# # STT SERVICE
# # ====================

# class STTService:
#     def __init__(self, api_key: str = GROQ_API_KEY):
#         self.client = Groq(api_key=api_key) if api_key else None
    
#     def transcribe(self, audio_path: str) -> Optional[str]:
#         if not self.client:
#             return None
        
#         try:
#             with open(audio_path, 'rb') as file:
#                 transcription = self.client.audio.transcriptions.create(
#                     file=(audio_path, file.read()),
#                     model="whisper-large-v3",
#                     language="fr"
#                 )
#             return transcription.text
#         except Exception as e:
#             logger.error(f"❌ STT error: {e}")
#             return None

# # ====================
# # FASTAPI APP
# # ====================

# app = FastAPI(title="EDG M'Mali OPTIMISÉ", version="2.5.0")

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# logger.info("🚀 Initialisation services...")
# rag_service = RAGService()
# llm_service = LLMService()
# intent_classifier = IntentClassifier()
# stt_service = STTService()

# AUDIO_DIR = Path("temp_audio")
# AUDIO_DIR.mkdir(exist_ok=True)

# # ====================
# # MODELS
# # ====================

# class ChatRequest(BaseModel):
#     message: str
#     user_id: str = "demo"
#     language: str = "fr"
#     conversation_history: Optional[List[dict]] = []

# class ChatResponse(BaseModel):
#     response: str
#     intent: str
#     processing_time_ms: float
#     suggestions: List[str] = []
#     sources: List[str] = []

# # ====================
# # ENDPOINTS
# # ====================

# @app.get("/")
# def root():
#     return {
#         "app": "EDG M'Mali OPTIMISÉ",
#         "version": "2.5.0",
#         "optimizations": ["Intent fixed", "Cache improved", "Performance++"],
#         "status": "operational"
#     }

# @app.get("/health")
# def health():
#     return {
#         "status": "healthy",
#         "services": {
#             "rag": rag_service.collection is not None,
#             "llm": llm_service.client is not None,
#             "stt": stt_service.client is not None,
#             "tts": False
#         }
#     }

# @app.post("/api/chat/text", response_model=ChatResponse)
# def chat_text(request: ChatRequest):
#     start = time.time()
    
#     try:
#         # 1. Intent
#         intent = intent_classifier.classify(request.message)
#         logger.info(f"📝 {request.message[:50]}... → {intent}")
        
#         # 2. RAG
#         context = rag_service.get_context(request.message)
        
#         # 3. LLM
#         response_text = llm_service.generate(request.message, context)
        
#         if not response_text:
#             response_text = "Désolé, problème technique. Appelez le 117 (gratuit 24h/24). 🔧"
        
#         # 4. Suggestions intelligentes contextuelles
#         message_lower = request.message.lower()
        
#         suggestions_map = {
#             "paiement": {
#                 "keywords": {
#                     "orange|mtn|moov|mobile": ["Payer via banque", "Payer en agence", "Autres moyens"],
#                     "retard|impayé": ["Frais retard", "Éviter coupure", "Arrangement"],
#                     "délai": ["Date limite paiement", "Pénalités retard", "Moyens rapides"]
#                 },
#                 "default": ["Moyens paiement", "Délais", "Que faire si retard?"]
#             },
#             "panne": {
#                 "keywords": {
#                     "courant|électricité": ["Vérifier compteur", "Panne quartier?", "Signaler au 117"],
#                     "réparation|délai": ["Suivi ticket", "Temps intervention", "Priorités"],
#                     "quartier": ["Autres zones touchées?", "Coupure programmée?", "Créer ticket"]
#                 },
#                 "default": ["Signaler panne", "Appeler 117", "Délai réparation"]
#             },
#             "facturation": {
#                 "keywords": {
#                     "comprendre|expliquer": ["Calcul montant", "Taxes", "Historique conso"],
#                     "tranche|tarif": ["Ma tranche", "Économiser", "Détails tarifs"],
#                     "contester|erreur": ["Procédure", "Délai réponse", "Documents"]
#                 },
#                 "default": ["Comprendre facture", "Tranches", "Contester"]
#             },
#             "abonnement": {
#                 "keywords": {
#                     "nouveau|souscrire": ["Documents requis", "Coût", "Délai"],
#                     "changer|modifier": ["Mono→Tri", "Coût changement", "Procédure"],
#                     "résilier|arrêter": ["Préavis", "Solde", "Restitution"]
#                 },
#                 "default": ["Nouveau contrat", "Changer type", "Résilier"]
#             },
#             "economie": {
#                 "keywords": {
#                     "réduire|baisser": ["LED vs classique", "Clim économique", "Compteur intelligent"],
#                     "led|ampoule": ["Où acheter", "Économie réelle", "Installation"],
#                     "consommation": ["Suivre conso", "Appareils énergivores", "Conseils"]
#                 },
#                 "default": ["Conseils économie", "LED", "Réduire facture"]
#             },
#             "contact": {
#                 "keywords": {
#                     "numéro|téléphone": ["117 urgence", "Agence proche", "Email EDG"],
#                     "agence|bureau": ["Adresses", "Horaires", "Services"],
#                     "urgence": ["Quand appeler 117", "Autres contacts", "WhatsApp"]
#                 },
#                 "default": ["117 urgence", "Agences", "Horaires"]
#             },
#             "general": {
#                 "keywords": {},
#                 "default": ["Payer facture", "Signaler panne", "Infos EDG"]
#             }
#         }
        
#         # Détection contexte
#         intent_config = suggestions_map.get(intent, suggestions_map["general"])
#         suggestions = intent_config["default"]
        
#         for pattern, suggs in intent_config.get("keywords", {}).items():
#             if any(kw in message_lower for kw in pattern.split("|")):
#                 suggestions = suggs
#                 break
        
#         processing_time = (time.time() - start) * 1000
        
#         # Track for analytics
#         track_conversation(request.user_id, request.message, response_text, intent, processing_time)
        
#         return ChatResponse(
#             response=response_text,
#             intent=intent,
#             processing_time_ms=processing_time,
#             suggestions=suggestions,
#             sources=[]
#         )
        
#     except Exception as e:
#         logger.error(f"❌ Error: {e}")
#         raise HTTPException(500, str(e))

# @app.post("/api/chat/voice")
# def chat_voice(audio: UploadFile = File(...), user_id: str = "demo"):
#     start = time.time()
    
#     try:
#         audio_id = str(uuid.uuid4())
#         input_path = AUDIO_DIR / f"{audio_id}.webm"
        
#         with open(input_path, "wb") as f:
#             f.write(audio.file.read())
        
#         text = stt_service.transcribe(str(input_path))
        
#         if not text:
#             raise HTTPException(400, "Transcription failed")
        
#         intent = intent_classifier.classify(text)
#         context = rag_service.get_context(text)
#         response_text = llm_service.generate(text, context)
        
#         if not response_text:
#             response_text = "Problème technique. Appelez 117. 🔧"
        
#         processing_time = (time.time() - start) * 1000
        
#         return {
#             "transcription": text,
#             "response": response_text,
#             "intent": intent,
#             "audio_url": None,
#             "processing_time_ms": processing_time
#         }
        
#     except Exception as e:
#         logger.error(f"❌ Error: {e}")
#         raise HTTPException(500, str(e))

# @app.get("/api/stats")
# def get_stats():
#     return {
#         "cache": {
#             "llm_size": len(llm_service.cache),
#             "llm_maxsize": llm_service.cache.maxsize,
#             "intent_size": len(intent_classifier.cache),
#             "intent_maxsize": intent_classifier.cache.maxsize
#         },
#         "knowledge_base": {
#             "documents": rag_service.collection.count() if rag_service.collection else 0
#         },
#         "optimizations": [
#             "Intent rules fixed",
#             "Cache TTL 2h (was 1h)",
#             "Cache size 2000 (was 1000)",
#             "Context reduced 1200 chars",
#             "Temperature 0.5 (was 0.7)"
#         ]
#     }

# @app.get("/api/analytics")
# def get_analytics():
#     """Analytics endpoint for dashboard"""
#     convs = analytics_data["conversations"]
#     times = analytics_data["response_times"]
    
#     avg_time = sum(times) / len(times) / 1000 if times else 0
#     total_convs = len(convs)
    
#     # Calculate resolution rate (no "117" in response = resolved)
#     resolved = sum(1 for c in convs if "117" not in c.get("response", ""))
#     resolution_rate = int(resolved / total_convs * 100) if total_convs > 0 else 0
    
#     # Calculate satisfaction (response length > 50 chars = satisfied)
#     satisfied = sum(1 for c in convs if len(c.get("response", "")) > 50)
#     satisfaction_rate = int(satisfied / total_convs * 100) if total_convs > 0 else 0
    
#     return {
#         "total_conversations": total_convs,
#         "avg_response_time": round(avg_time, 2),
#         "resolution_rate": resolution_rate,
#         "satisfaction_rate": satisfaction_rate,
#         "intents": analytics_data["intents"],
#         "response_times": [round(t/1000, 2) for t in times[-20:]],
#         "last_conversations": convs[-10:]
#     }

# if __name__ == "__main__":
#     import uvicorn
    
#     logger.info("="*70)
#     logger.info("🚀 EDG M'MALI - OPTIMISÉ POUR DÉMO")
#     logger.info("="*70)
#     logger.info(f"✅ RAG: {rag_service.collection.count() if rag_service.collection else 0} docs")
#     logger.info(f"✅ LLM: Groq Llama 3.3")
#     logger.info(f"✅ Cache: 2h TTL, 2000 entries")
#     logger.info(f"✅ Intent: Rules fixed")
#     logger.info("="*70)
    
#     uvicorn.run(app, host="0.0.0.0", port=8003)






# """
# EDG M'MALI - Backend Production OPTIMISÉ
# Corrections: Intent classification, Cache, Performance
# """

# from fastapi import FastAPI, File, UploadFile, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.responses import FileResponse
# from pydantic import BaseModel
# from typing import Optional, List, Dict
# import os
# import time
# import uuid
# from pathlib import Path
# from dotenv import load_dotenv
# import chromadb
# from sentence_transformers import SentenceTransformer
# from cachetools import TTLCache
# import logging
# from groq import Groq
# from datetime import datetime

# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# logger = logging.getLogger(__name__)

# load_dotenv()

# GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
# CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
# MODEL_NAME = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

# # Analytics storage
# analytics_data = {
#     "conversations": [],
#     "intents": {},
#     "response_times": []
# }

# def track_conversation(user_id: str, message: str, response: str, intent: str, time_ms: float):
#     """Track conversation for analytics"""
#     analytics_data["conversations"].append({
#         "timestamp": datetime.now().isoformat(),
#         "user_id": user_id,
#         "message": message,
#         "response": response,
#         "intent": intent,
#         "time_ms": time_ms
#     })
    
#     if len(analytics_data["conversations"]) > 1000:
#         analytics_data["conversations"] = analytics_data["conversations"][-1000:]
    
#     analytics_data["intents"][intent] = analytics_data["intents"].get(intent, 0) + 1
#     analytics_data["response_times"].append(time_ms)
    
#     if len(analytics_data["response_times"]) > 100:
#         analytics_data["response_times"] = analytics_data["response_times"][-100:]

# # ====================
# # RAG SERVICE
# # ====================

# class RAGService:
#     def __init__(self, chroma_path: str = CHROMA_PATH, model_name: str = MODEL_NAME):
#         logger.info("🔄 Initialisation RAG...")
#         self.model = SentenceTransformer(model_name)
        
#         try:
#             self.client = chromadb.PersistentClient(path=chroma_path)
#             self.collection = self.client.get_collection(name="edg_knowledge")
#             logger.info(f"✅ RAG: {self.collection.count()} documents")
#         except Exception as e:
#             logger.error(f"❌ RAG error: {e}")
#             self.collection = None
    
#     def retrieve(self, query: str, n_results: int = 3) -> List[Dict]:
#         if not self.collection:
#             return []
        
#         try:
#             query_embedding = self.model.encode([query])
#             results = self.collection.query(query_embeddings=query_embedding.tolist(), n_results=n_results)
            
#             docs = []
#             if results['metadatas']:
#                 for i in range(len(results['metadatas'][0])):
#                     docs.append({
#                         "question": results['metadatas'][0][i]['question'],
#                         "reponse": results['metadatas'][0][i]['reponse'],
#                         "categorie": results['metadatas'][0][i]['categorie']
#                     })
            
#             return docs
#         except Exception as e:
#             logger.error(f"❌ RAG error: {e}")
#             return []
    
#     def get_context(self, query: str, max_length: int = 1200) -> str:
#         docs = self.retrieve(query, n_results=2)  # Réduit à 2 pour performance
        
#         if not docs:
#             return "Aucun contexte."
        
#         context = []
#         current_len = 0
        
#         for doc in docs:
#             text = f"Q: {doc['question']}\nR: {doc['reponse'][:400]}\n"  # Limite longueur réponse
#             if current_len + len(text) < max_length:
#                 context.append(text)
#                 current_len += len(text)
        
#         return "\n".join(context)

# # ====================
# # LLM SERVICE OPTIMISÉ
# # ====================

# class LLMService:
#     def __init__(self, api_key: str = GROQ_API_KEY):
#         self.api_key = api_key
#         self.client = Groq(api_key=self.api_key) if self.api_key else None
#         self.cache = TTLCache(maxsize=2000, ttl=7200)  # Cache 2h, plus large
    
#     def generate(self, query: str, context: str, temperature: float = 0.5, max_tokens: int = 400) -> Optional[str]:
#         if not self.client:
#             return None
        
#         cache_key = query.lower().strip().replace("?", "").replace("!", "")[:80]
        
#         if cache_key in self.cache:
#             logger.info("⚡ Cache HIT")
#             return self.cache[cache_key]
        
#         try:
#             system_prompt = """Tu es M'Mali, assistant virtuel EDG Guinée.

# RÈGLES STRICTES:
# 1. Réponds TOUJOURS avec confiance en 2-3 phrases claires
# 2. Utilise UNIQUEMENT le contexte fourni pour répondre
# 3. Ne JAMAIS suggérer d'appeler le 117 (sauf électrocution/incendie/danger immédiat)
# 4. Si info manquante: propose solution alternative ou dis "Consultez edg-guinee.com"
# 5. Termine positivement sans redirection téléphonique
# 6. Sois professionnel, utile, direct"""

#             user_prompt = f"""Contexte:\n{context}\n\nQuestion: {query}\n\nRéponse courte:"""

#             response = self.client.chat.completions.create(
#                 model="llama-3.3-70b-versatile",
#                 messages=[
#                     {"role": "system", "content": system_prompt},
#                     {"role": "user", "content": user_prompt}
#                 ],
#                 temperature=temperature,
#                 max_tokens=max_tokens,
#                 top_p=0.9  # Ajout pour cohérence
#             )
            
#             result = response.choices[0].message.content.strip()
#             self.cache[cache_key] = result
            
#             logger.info(f"✅ LLM: {len(result)} chars")
#             return result
                
#         except Exception as e:
#             logger.error(f"❌ LLM error: {e}")
#             return None

# # ====================
# # INTENT CLASSIFIER CORRIGÉ
# # ====================

# class IntentClassifier:
#     INTENT_KEYWORDS = {
#         "paiement": ["payer", "paiement", "orange money", "mtn", "moov", "régler", "verser"],
#         "facturation": ["comprendre facture", "expliquer facture", "tranche tarifaire", "tarif", "kWh"],
#         "panne": ["panne", "courant", "coupure", "électricité", "délestage"],
#         "abonnement": ["abonnement", "souscrire", "nouveau", "contrat", "résilier"],
#         "economie": ["économiser", "réduire consommation", "LED", "baisser facture"],
#         "contact": ["numéro", "téléphone", "agence", "adresse", "où trouver"]
#     }
    
#     def __init__(self):
#         self.cache = TTLCache(maxsize=1000, ttl=7200)
    
#     def classify(self, text: str) -> str:
#         text_clean = text.lower().strip()
        
#         if text_clean in self.cache:
#             return self.cache[text_clean]
        
#         if "payer" in text_clean and "facture" in text_clean:
#             self.cache[text_clean] = "paiement"
#             return "paiement"
        
#         if "courant" in text_clean or ("plus" in text_clean and "électricité" in text_clean):
#             self.cache[text_clean] = "panne"
#             return "panne"
        
#         if any(w in text_clean for w in ["numéro", "téléphone", "agence"]):
#             self.cache[text_clean] = "contact"
#             return "contact"
        
#         scores = {}
#         for intent, keywords in self.INTENT_KEYWORDS.items():
#             score = sum(3 if kw in text_clean else 0 for kw in keywords)
#             if score > 0:
#                 scores[intent] = score
        
#         intent = max(scores, key=scores.get) if scores else "general"
#         self.cache[text_clean] = intent
#         return intent

# # ====================
# # STT SERVICE
# # ====================

# class STTService:
#     def __init__(self, api_key: str = GROQ_API_KEY):
#         self.client = Groq(api_key=api_key) if api_key else None
    
#     def transcribe(self, audio_path: str) -> Optional[str]:
#         if not self.client:
#             return None
        
#         try:
#             with open(audio_path, 'rb') as file:
#                 transcription = self.client.audio.transcriptions.create(
#                     file=(audio_path, file.read()),
#                     model="whisper-large-v3",
#                     language="fr"
#                 )
#             return transcription.text
#         except Exception as e:
#             logger.error(f"❌ STT error: {e}")
#             return None

# # ====================
# # FASTAPI APP
# # ====================

# app = FastAPI(title="EDG M'Mali OPTIMISÉ", version="2.5.0")

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# logger.info("🚀 Initialisation services...")
# rag_service = RAGService()
# llm_service = LLMService()
# intent_classifier = IntentClassifier()
# stt_service = STTService()

# AUDIO_DIR = Path("temp_audio")
# AUDIO_DIR.mkdir(exist_ok=True)

# # ====================
# # MODELS
# # ====================

# class ChatRequest(BaseModel):
#     message: str
#     user_id: str = "demo"
#     language: str = "fr"
#     conversation_history: Optional[List[dict]] = []

# class ChatResponse(BaseModel):
#     response: str
#     intent: str
#     processing_time_ms: float
#     suggestions: List[str] = []
#     sources: List[str] = []

# # ====================
# # ENDPOINTS
# # ====================

# @app.get("/")
# def root():
#     return {
#         "app": "EDG M'Mali OPTIMISÉ",
#         "version": "2.5.0",
#         "optimizations": ["Intent fixed", "Cache improved", "Performance++"],
#         "status": "operational"
#     }

# @app.get("/health")
# def health():
#     return {
#         "status": "healthy",
#         "services": {
#             "rag": rag_service.collection is not None,
#             "llm": llm_service.client is not None,
#             "stt": stt_service.client is not None,
#             "tts": False
#         }
#     }

# @app.post("/api/chat/text", response_model=ChatResponse)
# def chat_text(request: ChatRequest):
#     start = time.time()
    
#     try:
#         # 1. Intent
#         intent = intent_classifier.classify(request.message)
#         logger.info(f"📝 {request.message[:50]}... → {intent}")
        
#         # 2. RAG
#         context = rag_service.get_context(request.message)
        
#         # 3. LLM
#         response_text = llm_service.generate(request.message, context)
        
#         if not response_text:
#             response_text = "Je m'excuse, je n'ai pas toutes les informations nécessaires. Puis-je vous aider avec autre chose concernant EDG?"
        
#         # 4. Suggestions intelligentes contextuelles
#         message_lower = request.message.lower()
        
#         suggestions_map = {
#             "paiement": {
#                 "keywords": {
#                     "orange|mtn|moov|mobile": ["Payer via banque", "Payer en agence", "Autres moyens"],
#                     "retard|impayé": ["Frais retard", "Éviter coupure", "Arrangement"],
#                     "délai": ["Date limite paiement", "Pénalités retard", "Moyens rapides"]
#                 },
#                 "default": ["Moyens paiement", "Délais", "Que faire si retard?"]
#             },
#             "panne": {
#                 "keywords": {
#                     "courant|électricité": ["Vérifier compteur", "Panne quartier?", "Vérifier disjoncteurs"],
#                     "réparation|délai": ["Suivi intervention", "Temps intervention", "Priorités"],
#                     "quartier": ["Autres zones touchées?", "Coupure programmée?", "Créer ticket web"]
#                 },
#                 "default": ["Signaler en ligne", "Vérifier installation", "Pannes fréquentes"]
#             },
#             "facturation": {
#                 "keywords": {
#                     "comprendre|expliquer": ["Calcul montant", "Taxes", "Historique conso"],
#                     "tranche|tarif": ["Ma tranche", "Économiser", "Détails tarifs"],
#                     "contester|erreur": ["Procédure", "Délai réponse", "Documents"]
#                 },
#                 "default": ["Comprendre facture", "Tranches", "Contester"]
#             },
#             "abonnement": {
#                 "keywords": {
#                     "nouveau|souscrire": ["Documents requis", "Coût", "Délai"],
#                     "changer|modifier": ["Mono→Tri", "Coût changement", "Procédure"],
#                     "résilier|arrêter": ["Préavis", "Solde", "Restitution"]
#                 },
#                 "default": ["Nouveau contrat", "Changer type", "Résilier"]
#             },
#             "economie": {
#                 "keywords": {
#                     "réduire|baisser": ["LED vs classique", "Clim économique", "Compteur intelligent"],
#                     "led|ampoule": ["Où acheter", "Économie réelle", "Installation"],
#                     "consommation": ["Suivre conso", "Appareils énergivores", "Conseils"]
#                 },
#                 "default": ["Conseils économie", "LED", "Réduire facture"]
#             },
#             "contact": {
#                 "keywords": {
#                     "numéro|téléphone": ["Contact urgence", "Email EDG", "WhatsApp EDG"],
#                     "agence|bureau": ["Adresses agences", "Horaires", "Services en ligne"],
#                     "urgence": ["Signalement en ligne", "Email contact", "Chat direct"]
#                 },
#                 "default": ["Agences EDG", "Contact email", "Services web"]
#             },
#             "general": {
#                 "keywords": {},
#                 "default": ["Payer facture", "Signaler panne", "Infos EDG"]
#             }
#         }
        
#         # Détection contexte
#         intent_config = suggestions_map.get(intent, suggestions_map["general"])
#         suggestions = intent_config["default"]
        
#         for pattern, suggs in intent_config.get("keywords", {}).items():
#             if any(kw in message_lower for kw in pattern.split("|")):
#                 suggestions = suggs
#                 break
        
#         processing_time = (time.time() - start) * 1000
        
#         # Track for analytics
#         track_conversation(request.user_id, request.message, response_text, intent, processing_time)
        
#         return ChatResponse(
#             response=response_text,
#             intent=intent,
#             processing_time_ms=processing_time,
#             suggestions=suggestions,
#             sources=[]
#         )
        
#     except Exception as e:
#         logger.error(f"❌ Error: {e}")
#         raise HTTPException(500, str(e))

# @app.post("/api/chat/voice")
# def chat_voice(audio: UploadFile = File(...), user_id: str = "demo"):
#     start = time.time()
    
#     try:
#         audio_id = str(uuid.uuid4())
#         input_path = AUDIO_DIR / f"{audio_id}.webm"
        
#         with open(input_path, "wb") as f:
#             f.write(audio.file.read())
        
#         text = stt_service.transcribe(str(input_path))
        
#         if not text:
#             raise HTTPException(400, "Transcription failed")
        
#         intent = intent_classifier.classify(text)
#         context = rag_service.get_context(text)
#         response_text = llm_service.generate(text, context)
        
#         if not response_text:
#             response_text = "Je n'ai pas toutes les informations. Puis-je vous aider autrement?"
        
#         processing_time = (time.time() - start) * 1000
        
#         return {
#             "transcription": text,
#             "response": response_text,
#             "intent": intent,
#             "audio_url": None,
#             "processing_time_ms": processing_time
#         }
        
#     except Exception as e:
#         logger.error(f"❌ Error: {e}")
#         raise HTTPException(500, str(e))

# @app.get("/api/stats")
# def get_stats():
#     return {
#         "cache": {
#             "llm_size": len(llm_service.cache),
#             "llm_maxsize": llm_service.cache.maxsize,
#             "intent_size": len(intent_classifier.cache),
#             "intent_maxsize": intent_classifier.cache.maxsize
#         },
#         "knowledge_base": {
#             "documents": rag_service.collection.count() if rag_service.collection else 0
#         },
#         "optimizations": [
#             "Intent rules fixed",
#             "Cache TTL 2h (was 1h)",
#             "Cache size 2000 (was 1000)",
#             "Context reduced 1200 chars",
#             "Temperature 0.5 (was 0.7)"
#         ]
#     }

# @app.get("/api/analytics")
# def get_analytics():
#     """Analytics endpoint for dashboard"""
#     convs = analytics_data["conversations"]
#     times = analytics_data["response_times"]
    
#     avg_time = sum(times) / len(times) / 1000 if times else 0
#     total_convs = len(convs)
    
#     # Calculate resolution rate (no "117" in response = resolved)
#     resolved = sum(1 for c in convs if "117" not in c.get("response", ""))
#     resolution_rate = int(resolved / total_convs * 100) if total_convs > 0 else 0
    
#     # Calculate satisfaction (response length > 50 chars = satisfied)
#     satisfied = sum(1 for c in convs if len(c.get("response", "")) > 50)
#     satisfaction_rate = int(satisfied / total_convs * 100) if total_convs > 0 else 0
    
#     return {
#         "total_conversations": total_convs,
#         "avg_response_time": round(avg_time, 2),
#         "resolution_rate": resolution_rate,
#         "satisfaction_rate": satisfaction_rate,
#         "intents": analytics_data["intents"],
#         "response_times": [round(t/1000, 2) for t in times[-20:]],
#         "last_conversations": convs[-10:]
#     }

# if __name__ == "__main__":
#     import uvicorn
    
#     logger.info("="*70)
#     logger.info("🚀 EDG M'MALI - OPTIMISÉ POUR DÉMO")
#     logger.info("="*70)
#     logger.info(f"✅ RAG: {rag_service.collection.count() if rag_service.collection else 0} docs")
#     logger.info(f"✅ LLM: Groq Llama 3.3")
#     logger.info(f"✅ Cache: 2h TTL, 2000 entries")
#     logger.info(f"✅ Intent: Rules fixed")
#     logger.info("="*70)
    
#     uvicorn.run(app, host="0.0.0.0", port=8003)










"""
EDG M'MALI - Backend Production OPTIMISÉ
Corrections: Intent classification, Cache, Performance
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict
import os
import time
import uuid
from pathlib import Path
from dotenv import load_dotenv
import chromadb
from sentence_transformers import SentenceTransformer
from cachetools import TTLCache
import logging
from groq import Groq
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

# Analytics storage
analytics_data = {
    "conversations": [],
    "intents": {},
    "response_times": []
}

def track_conversation(user_id: str, message: str, response: str, intent: str, time_ms: float):
    """Track conversation for analytics"""
    analytics_data["conversations"].append({
        "timestamp": datetime.now().isoformat(),
        "user_id": user_id,
        "message": message,
        "response": response,
        "intent": intent,
        "time_ms": time_ms
    })
    
    if len(analytics_data["conversations"]) > 1000:
        analytics_data["conversations"] = analytics_data["conversations"][-1000:]
    
    analytics_data["intents"][intent] = analytics_data["intents"].get(intent, 0) + 1
    analytics_data["response_times"].append(time_ms)
    
    if len(analytics_data["response_times"]) > 100:
        analytics_data["response_times"] = analytics_data["response_times"][-100:]

# ====================
# RAG SERVICE
# ====================

class RAGService:
    def __init__(self, chroma_path: str = CHROMA_PATH, model_name: str = MODEL_NAME):
        logger.info("🔄 Initialisation RAG...")
        self.model = SentenceTransformer(model_name)
        
        try:
            self.client = chromadb.PersistentClient(path=chroma_path)
            self.collection = self.client.get_collection(name="edg_knowledge")
            logger.info(f"✅ RAG: {self.collection.count()} documents")
        except Exception as e:
            logger.error(f"❌ RAG error: {e}")
            self.collection = None
    
    def retrieve(self, query: str, n_results: int = 3) -> List[Dict]:
        if not self.collection:
            return []
        
        try:
            query_embedding = self.model.encode([query])
            results = self.collection.query(query_embeddings=query_embedding.tolist(), n_results=n_results)
            
            docs = []
            if results['metadatas']:
                for i in range(len(results['metadatas'][0])):
                    docs.append({
                        "question": results['metadatas'][0][i]['question'],
                        "reponse": results['metadatas'][0][i]['reponse'],
                        "categorie": results['metadatas'][0][i]['categorie']
                    })
            
            return docs
        except Exception as e:
            logger.error(f"❌ RAG error: {e}")
            return []
    
    def get_context(self, query: str, max_length: int = 1200) -> str:
        docs = self.retrieve(query, n_results=2)  # Réduit à 2 pour performance
        
        if not docs:
            return "Aucun contexte."
        
        context = []
        current_len = 0
        
        for doc in docs:
            text = f"Q: {doc['question']}\nR: {doc['reponse'][:400]}\n"  # Limite longueur réponse
            if current_len + len(text) < max_length:
                context.append(text)
                current_len += len(text)
        
        return "\n".join(context)

# ====================
# LLM SERVICE OPTIMISÉ
# ====================

class LLMService:
    def __init__(self, api_key: str = GROQ_API_KEY):
        self.api_key = api_key
        self.client = Groq(api_key=self.api_key) if self.api_key else None
        self.cache = TTLCache(maxsize=2000, ttl=7200)  # Cache 2h, plus large
    
    def generate(self, query: str, context: str, temperature: float = 0.5, max_tokens: int = 400) -> Optional[str]:
        if not self.client:
            return None
        
        cache_key = query.lower().strip().replace("?", "").replace("!", "")[:80]
        
        if cache_key in self.cache:
            logger.info("⚡ Cache HIT")
            return self.cache[cache_key]
        
        try:
            system_prompt = """Tu es M'Mali, assistant virtuel EDG Guinée.

RÈGLES STRICTES:
1. Réponds TOUJOURS avec confiance et précision en 2-3 phrases
2. Utilise UNIQUEMENT le contexte fourni - ne mentionne JAMAIS de site web ou numéro
3. INTERDIT de suggérer site edg-guinee.com ou numéro 117 (sauf incendie/électrocution/court-circuit)
4. Si info manquante: reformule avec ce que tu sais ou propose d'explorer autre aspect
5. Fournis réponses directes et actionnables sans redirection externe
6. Sois professionnel, autonome, utile"""

            user_prompt = f"""Contexte:\n{context}\n\nQuestion: {query}\n\nRéponse directe et complète:"""

            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=0.9  # Ajout pour cohérence
            )
            
            result = response.choices[0].message.content.strip()
            self.cache[cache_key] = result
            
            logger.info(f"✅ LLM: {len(result)} chars")
            return result
                
        except Exception as e:
            logger.error(f"❌ LLM error: {e}")
            return None

# ====================
# INTENT CLASSIFIER CORRIGÉ
# ====================

class IntentClassifier:
    INTENT_KEYWORDS = {
        "paiement": ["payer", "paiement", "orange money", "mtn", "moov", "régler", "verser"],
        "facturation": ["comprendre facture", "expliquer facture", "tranche tarifaire", "tarif", "kWh"],
        "panne": ["panne", "courant", "coupure", "électricité", "délestage"],
        "abonnement": ["abonnement", "souscrire", "nouveau", "contrat", "résilier"],
        "economie": ["économiser", "réduire consommation", "LED", "baisser facture"],
        "contact": ["numéro", "téléphone", "agence", "adresse", "où trouver"]
    }
    
    def __init__(self):
        self.cache = TTLCache(maxsize=1000, ttl=7200)
    
    def classify(self, text: str) -> str:
        text_clean = text.lower().strip()
        
        if text_clean in self.cache:
            return self.cache[text_clean]
        
        if "payer" in text_clean and "facture" in text_clean:
            self.cache[text_clean] = "paiement"
            return "paiement"
        
        if "courant" in text_clean or ("plus" in text_clean and "électricité" in text_clean):
            self.cache[text_clean] = "panne"
            return "panne"
        
        if any(w in text_clean for w in ["numéro", "téléphone", "agence"]):
            self.cache[text_clean] = "contact"
            return "contact"
        
        scores = {}
        for intent, keywords in self.INTENT_KEYWORDS.items():
            score = sum(3 if kw in text_clean else 0 for kw in keywords)
            if score > 0:
                scores[intent] = score
        
        intent = max(scores, key=scores.get) if scores else "general"
        self.cache[text_clean] = intent
        return intent

# ====================
# STT SERVICE
# ====================

class STTService:
    def __init__(self, api_key: str = GROQ_API_KEY):
        self.client = Groq(api_key=api_key) if api_key else None
    
    def transcribe(self, audio_path: str) -> Optional[str]:
        if not self.client:
            return None
        
        try:
            with open(audio_path, 'rb') as file:
                transcription = self.client.audio.transcriptions.create(
                    file=(audio_path, file.read()),
                    model="whisper-large-v3",
                    language="fr"
                )
            return transcription.text
        except Exception as e:
            logger.error(f"❌ STT error: {e}")
            return None

# ====================
# FASTAPI APP
# ====================

app = FastAPI(title="EDG M'Mali OPTIMISÉ", version="2.5.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger.info("🚀 Initialisation services...")
rag_service = RAGService()
llm_service = LLMService()
intent_classifier = IntentClassifier()
stt_service = STTService()

AUDIO_DIR = Path("temp_audio")
AUDIO_DIR.mkdir(exist_ok=True)

# ====================
# MODELS
# ====================

class ChatRequest(BaseModel):
    message: str
    user_id: str = "demo"
    language: str = "fr"
    conversation_history: Optional[List[dict]] = []

class ChatResponse(BaseModel):
    response: str
    intent: str
    processing_time_ms: float
    suggestions: List[str] = []
    sources: List[str] = []

# ====================
# ENDPOINTS
# ====================

@app.get("/")
def root():
    return {
        "app": "EDG M'Mali OPTIMISÉ",
        "version": "2.5.0",
        "optimizations": ["Intent fixed", "Cache improved", "Performance++"],
        "status": "operational"
    }

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "services": {
            "rag": rag_service.collection is not None,
            "llm": llm_service.client is not None,
            "stt": stt_service.client is not None,
            "tts": False
        }
    }

@app.post("/api/chat/text", response_model=ChatResponse)
def chat_text(request: ChatRequest):
    start = time.time()
    
    try:
        # 1. Intent
        intent = intent_classifier.classify(request.message)
        logger.info(f"📝 {request.message[:50]}... → {intent}")
        
        # 2. RAG
        context = rag_service.get_context(request.message)
        
        # 3. LLM
        response_text = llm_service.generate(request.message, context)
        
        if not response_text:
            response_text = "Je m'excuse, je n'ai pas toutes les informations nécessaires. Puis-je vous aider avec autre chose concernant EDG?"
        
        # 4. Suggestions intelligentes contextuelles
        message_lower = request.message.lower()
        
        suggestions_map = {
            "paiement": {
                "keywords": {
                    "orange|mtn|moov|mobile": ["Payer via banque", "Payer en agence", "Autres moyens"],
                    "retard|impayé": ["Frais retard", "Éviter coupure", "Arrangement"],
                    "délai": ["Date limite paiement", "Pénalités retard", "Moyens rapides"]
                },
                "default": ["Moyens paiement", "Délais", "Que faire si retard?"]
            },
            "panne": {
                "keywords": {
                    "courant|électricité": ["Vérifier compteur", "Panne quartier?", "Vérifier disjoncteurs"],
                    "réparation|délai": ["Suivi intervention", "Temps intervention", "Priorités"],
                    "quartier": ["Autres zones touchées?", "Coupure programmée?", "Créer signalement"]
                },
                "default": ["Vérifier installation", "Diagnostic panne", "Pannes fréquentes"]
            },
            "facturation": {
                "keywords": {
                    "comprendre|expliquer": ["Calcul montant", "Taxes", "Historique conso"],
                    "tranche|tarif": ["Ma tranche", "Économiser", "Détails tarifs"],
                    "contester|erreur": ["Procédure", "Délai réponse", "Documents"]
                },
                "default": ["Comprendre facture", "Tranches", "Contester"]
            },
            "abonnement": {
                "keywords": {
                    "nouveau|souscrire": ["Documents requis", "Coût", "Délai"],
                    "changer|modifier": ["Mono→Tri", "Coût changement", "Procédure"],
                    "résilier|arrêter": ["Préavis", "Solde", "Restitution"]
                },
                "default": ["Nouveau contrat", "Changer type", "Résilier"]
            },
            "economie": {
                "keywords": {
                    "réduire|baisser": ["LED vs classique", "Clim économique", "Compteur intelligent"],
                    "led|ampoule": ["Où acheter", "Économie réelle", "Installation"],
                    "consommation": ["Suivre conso", "Appareils énergivores", "Conseils"]
                },
                "default": ["Conseils économie", "LED", "Réduire facture"]
            },
            "contact": {
                "keywords": {
                    "numéro|téléphone": ["Contact urgence", "Email EDG", "WhatsApp EDG"],
                    "agence|bureau": ["Adresses agences", "Horaires ouverture", "Localisation"],
                    "urgence": ["Signalement direct", "Email contact", "Chat support"]
                },
                "default": ["Agences EDG", "Contact email", "Horaires"]
            },
            "general": {
                "keywords": {},
                "default": ["Payer facture", "Signaler panne", "Infos EDG"]
            }
        }
        
        # Détection contexte
        intent_config = suggestions_map.get(intent, suggestions_map["general"])
        suggestions = intent_config["default"]
        
        for pattern, suggs in intent_config.get("keywords", {}).items():
            if any(kw in message_lower for kw in pattern.split("|")):
                suggestions = suggs
                break
        
        processing_time = (time.time() - start) * 1000
        
        # Track for analytics
        track_conversation(request.user_id, request.message, response_text, intent, processing_time)
        
        return ChatResponse(
            response=response_text,
            intent=intent,
            processing_time_ms=processing_time,
            suggestions=suggestions,
            sources=[]
        )
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        raise HTTPException(500, str(e))

@app.post("/api/chat/voice")
def chat_voice(audio: UploadFile = File(...), user_id: str = "demo"):
    start = time.time()
    
    try:
        audio_id = str(uuid.uuid4())
        input_path = AUDIO_DIR / f"{audio_id}.webm"
        
        with open(input_path, "wb") as f:
            f.write(audio.file.read())
        
        text = stt_service.transcribe(str(input_path))
        
        if not text:
            raise HTTPException(400, "Transcription failed")
        
        intent = intent_classifier.classify(text)
        context = rag_service.get_context(text)
        response_text = llm_service.generate(text, context)
        
        if not response_text:
            response_text = "Je n'ai pas toutes les informations. Puis-je vous aider autrement?"
        
        processing_time = (time.time() - start) * 1000
        
        return {
            "transcription": text,
            "response": response_text,
            "intent": intent,
            "audio_url": None,
            "processing_time_ms": processing_time
        }
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        raise HTTPException(500, str(e))

@app.get("/api/stats")
def get_stats():
    return {
        "cache": {
            "llm_size": len(llm_service.cache),
            "llm_maxsize": llm_service.cache.maxsize,
            "intent_size": len(intent_classifier.cache),
            "intent_maxsize": intent_classifier.cache.maxsize
        },
        "knowledge_base": {
            "documents": rag_service.collection.count() if rag_service.collection else 0
        },
        "optimizations": [
            "Intent rules fixed",
            "Cache TTL 2h (was 1h)",
            "Cache size 2000 (was 1000)",
            "Context reduced 1200 chars",
            "Temperature 0.5 (was 0.7)"
        ]
    }

@app.get("/api/analytics")
def get_analytics():
    """Analytics endpoint for dashboard"""
    convs = analytics_data["conversations"]
    times = analytics_data["response_times"]
    
    avg_time = sum(times) / len(times) / 1000 if times else 0
    total_convs = len(convs)
    
    # Calculate resolution rate (no "117" in response = resolved)
    resolved = sum(1 for c in convs if "117" not in c.get("response", ""))
    resolution_rate = int(resolved / total_convs * 100) if total_convs > 0 else 0
    
    # Calculate satisfaction (response length > 50 chars = satisfied)
    satisfied = sum(1 for c in convs if len(c.get("response", "")) > 50)
    satisfaction_rate = int(satisfied / total_convs * 100) if total_convs > 0 else 0
    
    return {
        "total_conversations": total_convs,
        "avg_response_time": round(avg_time, 2),
        "resolution_rate": resolution_rate,
        "satisfaction_rate": satisfaction_rate,
        "intents": analytics_data["intents"],
        "response_times": [round(t/1000, 2) for t in times[-20:]],
        "last_conversations": convs[-10:]
    }

if __name__ == "__main__":
    import uvicorn
    
    logger.info("="*70)
    logger.info("🚀 EDG M'MALI - OPTIMISÉ POUR DÉMO")
    logger.info("="*70)
    logger.info(f"✅ RAG: {rag_service.collection.count() if rag_service.collection else 0} docs")
    logger.info(f"✅ LLM: Groq Llama 3.3")
    logger.info(f"✅ Cache: 2h TTL, 2000 entries")
    logger.info(f"✅ Intent: Rules fixed")
    logger.info("="*70)
    
    uvicorn.run(app, host="0.0.0.0", port=8003)
