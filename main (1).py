from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
import sqlite3
import requests
import os

app = FastAPI()

# Configuration de la base de données
def init_db():
    conn = sqlite3.connect("ma_boutique.db", check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS produits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prix TEXT NOT NULL,
            statut TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

# --- TABLEAU DE BORD WEB ADMIN ---
@app.get("/admin", response_class=HTMLResponse)
def afficher_admin():
    conn = sqlite3.connect("ma_boutique.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, nom, prix, statut FROM produits")
    produits = cursor.fetchall()
    conn.close()

    html_content = """
    <html>
        <head>
            <title>Gestion de Stock - Boutique</title>
            <meta charset="utf-8">
            <style>
                body { font-family: Arial; margin: 30px; background: #f4f4f9; }
                h2 { color: #333; }
                form { background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }
                input, select { padding: 10px; margin: 5px 0 15px 0; width: 100%; border: 1px solid #ccc; border-radius: 4px; }
                button { background: #25D366; color: white; border: none; padding: 10px 20px; border-radius: 4px; cursor: pointer; font-size: 16px; }
                table { width: 100%; background: white; border-collapse: collapse; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }
                th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
                th { background-color: #075E54; color: white; }
            </style>
        </head>
        <body>
            <h2>📱 Tableau de bord - Gestion des Produits WhatsApp</h2>
            <form action="/ajouter-produit" method="post">
                <h3>Ajouter un nouveau produit</h3>
                <label>Nom du produit :</label>
                <input type="text" name="nom" required placeholder="Ex: T-shirt tendance">
                <label>Prix :</label>
                <input type="text" name="prix" required placeholder="Ex: 5000 FCFA">
                <label>Statut :</label>
                <select name="statut">
                    <option value="disponible">Disponible</option>
                    <option value="rupture">Rupture de stock</option>
                </select>
                <button type="submit">Ajouter le produit</button>
            </form>
            <h3>📦 Liste de vos produits actuels</h3>
            <table>
                <tr><th>ID</th><th>Nom</th><th>Prix</th><th>Statut</th></tr>
    """
    for p in produits:
        couleur = "green" if p[3] == "disponible" else "red"
        html_content += f"<tr><td>{p[0]}</td><td>{p[1]}</td><td>{p[2]}</td><td style='color:{couleur}; font-weight:bold;'>{p[3]}</td></tr>"

    html_content += "</table></body></html>"
    return html_content

@app.post("/ajouter-produit")
def ajouter_produit(nom: str = Form(...), prix: str = Form(...), statut: str = Form(...)):
    conn = sqlite3.connect("ma_boutique.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO produits (nom, prix, statut) VALUES (?, ?, ?)", (nom, prix, statut))
    conn.commit()
    conn.close()
    return HTMLResponse("<h3>Produit ajouté avec succès ! <a href='/admin'>Retour au tableau de bord</a></h3>")

# --- WEBHOOK WHATSAPP ---
@app.get("/webhook")
async def verify_webhook(request: Request):
    hub_mode = request.query_params.get("hub.mode")
    hub_challenge = request.query_params.get("hub.challenge")
    hub_verify_token = request.query_params.get("hub.verify_token")
    
    # Votre jeton de vérification secret configuré sur Meta
    if hub_mode == "subscribe" and hub_verify_token == "mon_token_secret_123":
        return int(hub_challenge)
    return "Échec de la vérification", 403

@app.post("/webhook")
async def receive_message(request: Request):
    data = await request.json()
    try:
        entry = data["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]
        
        if "messages" in value:
            message_data = value["messages"][0]
            sender_phone = message_data["from"]
            message_body = message_data["text"]["body"].strip().lower()
            
            if message_body in ["1", "catalogue", "produits", "bonjour", "menu"]:
                conn = sqlite3.connect("ma_boutique.db")
                cursor = conn.cursor()
                cursor.execute("SELECT nom, prix FROM produits WHERE statut = 'disponible'")
                produits = cursor.fetchall()
                conn.close()
                
                if not produits:
                    reponse = "📦 Désolé, nous n'avons aucun produit disponible pour le moment."
                else:
                    reponse = "📦 **Voici nos produits disponibles :**\n\n"
                    for p in produits:
                        reponse += f"• {p[0]} - {p[1]}\n"
            else:
                reponse = "👋 Bienvenue ! Tapez '1' ou 'catalogue' pour voir nos produits disponibles."
                
            # Envoi de la réponse via l'API Meta
            TOKEN_META = os.getenv("TOKEN_META", "VOTRE_JETON_META")
            PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "VOTRE_PHONE_ID")
            url = f"https://graph.facebook.com/v17.0/{PHONE_NUMBER_ID}/messages"
            headers = {"Authorization": f"Bearer {TOKEN_META}", "Content-Type": "application/json"}
            payload = {"messaging_product": "whatsapp", "to": sender_phone, "type": "text", "text": {"body": reponse}}
            requests.post(url, headers=headers, json=payload)
            
    except Exception as e:
        print(f"Erreur : {e}")
        
    return {"status": "success"}
