from flask import Flask, request, redirect, url_for, Response
import sqlite3
import os
import csv
import io
from datetime import datetime
import statistics
import hashlib
import json

app = Flask(__name__)
DATABASE = "habitnum.db"

# ---------------------------------------------------
# Base de donnees
# ---------------------------------------------------

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reponses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            age INTEGER NOT NULL,
            niveau TEXT NOT NULL,
            heures_telephone REAL NOT NULL,
            heures_ordinateur REAL NOT NULL,
            reseau_prefere TEXT NOT NULL,
            activite_principale TEXT,
            appareil_principal TEXT,
            connexion_internet TEXT,
            empreinte TEXT UNIQUE
        )
    """)
    conn.commit()
    conn.close()

# ---------------------------------------------------
# Utilitaires
# ---------------------------------------------------

def generer_empreinte(age, niveau, heures_tel, heures_pc, reseau):
    chaine = f"{age}{niveau}{heures_tel}{heures_pc}{reseau}"
    return hashlib.md5(chaine.encode()).hexdigest()

def doublon_existe(empreinte):
    conn = get_db()
    result = conn.execute("SELECT id FROM reponses WHERE empreinte = ?", (empreinte,)).fetchone()
    conn.close()
    return result is not None

def charger_donnees():
    conn = get_db()
    rows = conn.execute("SELECT * FROM reponses ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def analyser_donnees(donnees):
    if not donnees:
        return None
    ages       = [d["age"] for d in donnees]
    tel        = [d["heures_telephone"] for d in donnees]
    pc         = [d["heures_ordinateur"] for d in donnees]
    reseaux    = [d["reseau_prefere"] for d in donnees]
    niveaux    = [d["niveau"] for d in donnees]
    appareils  = [d["appareil_principal"] for d in donnees if d["appareil_principal"]]
    connexions = [d["connexion_internet"] for d in donnees if d["connexion_internet"]]

    def freq(lst):
        f = {}
        for x in lst:
            f[x] = f.get(x, 0) + 1
        return f

    freq_reseaux    = freq(reseaux)
    freq_niveaux    = freq(niveaux)
    freq_appareils  = freq(appareils)
    freq_connexions = freq(connexions)
    total_num       = [t + p for t, p in zip(tel, pc)]
    niveaux_uniq    = list(freq_niveaux.keys())

    return {
        "total"           : len(donnees),
        "age_moyen"       : round(statistics.mean(ages), 1),
        "age_min"         : min(ages),
        "age_max"         : max(ages),
        "age_ecart"       : round(statistics.stdev(ages), 2) if len(ages) > 1 else 0,
        "tel_moyen"       : round(statistics.mean(tel), 1),
        "tel_max"         : max(tel),
        "pc_moyen"        : round(statistics.mean(pc), 1),
        "pc_max"          : max(pc),
        "total_num_moyen" : round(statistics.mean(total_num), 1),
        "total_num_max"   : max(total_num),
        "freq_reseaux"    : freq_reseaux,
        "freq_niveaux"    : freq_niveaux,
        "freq_appareils"  : freq_appareils,
        "freq_connexions" : freq_connexions,
        "reseau_dominant" : max(freq_reseaux, key=freq_reseaux.get),
        "tel_list"        : tel,
        "pc_list"         : pc,
        "niveaux_uniq"    : niveaux_uniq,
        "tel_par_niveau"  : [round(statistics.mean([d["heures_telephone"] for d in donnees if d["niveau"] == n]), 1) for n in niveaux_uniq],
        "pc_par_niveau"   : [round(statistics.mean([d["heures_ordinateur"] for d in donnees if d["niveau"] == n]), 1) for n in niveaux_uniq],
    }

# ---------------------------------------------------
# HTML de base
# ---------------------------------------------------

def base_html(titre, contenu):
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>{titre} - HabitNum</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet"/>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {{ background:#f0f4f8; font-family:'Segoe UI',sans-serif; }}
    .navbar {{ background:linear-gradient(135deg,#1a1a2e,#16213e); }}
    .navbar-brand,.nav-link {{ color:#e0e0e0!important; font-weight:600; }}
    .nav-link:hover {{ color:#fff!important; }}
    .card {{ border:none; border-radius:16px; box-shadow:0 4px 20px rgba(0,0,0,0.08); }}
    .btn-primary {{ background:linear-gradient(135deg,#667eea,#764ba2); border:none; }}
    .sc {{ border-radius:16px; padding:20px; text-align:center; color:white; }}
    .sc1 {{ background:linear-gradient(135deg,#667eea,#764ba2); }}
    .sc2 {{ background:linear-gradient(135deg,#11998e,#38ef7d); }}
    .sc3 {{ background:linear-gradient(135deg,#f7971e,#ffd200); }}
    .sc4 {{ background:linear-gradient(135deg,#f64f59,#c471ed); }}
    .hero {{ background:linear-gradient(135deg,#1a1a2e,#16213e); color:white; border-radius:20px; padding:50px; margin-bottom:30px; text-align:center; }}
    footer {{ background:#1a1a2e; color:#aaa; text-align:center; padding:20px; margin-top:60px; border-radius:16px 16px 0 0; }}
    .badge-r {{ background:linear-gradient(135deg,#667eea,#764ba2); color:white; padding:4px 12px; border-radius:20px; font-size:0.85rem; }}
  </style>
</head>
<body>
<nav class="navbar navbar-expand-lg mb-4">
  <div class="container">
    <a class="navbar-brand" href="/">HabitNum - INF232</a>
    <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#nav">
      <span class="navbar-toggler-icon"></span>
    </button>
    <div class="collapse navbar-collapse" id="nav">
      <div class="navbar-nav ms-auto">
        <a class="nav-link" href="/">Accueil</a>
        <a class="nav-link" href="/formulaire">Participer</a>
        <a class="nav-link" href="/analyse">Analyse</a>
        <a class="nav-link" href="/donnees">Donnees</a>
        <a class="nav-link fw-bold" style="color:#38ef7d!important" href="/export_csv">Exporter CSV</a>
      </div>
    </div>
  </div>
</nav>
<div class="container">
{contenu}
</div>
<footer>
  <p>HabitNum - TP INF232 EC2 | Application de collecte et analyse descriptive des donnees</p>
</footer>
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>"""

# ---------------------------------------------------
# Routes
# ---------------------------------------------------

# Initialisation base de donnees au demarrage (pour Gunicorn)
init_db()

@app.route("/")
def accueil():
    donnees = charger_donnees()
    stats   = analyser_donnees(donnees)

    stats_html = ""
    if stats:
        stats_html = f"""
        <div class="row g-3 mb-4">
          <div class="col-6 col-md-3"><div class="sc sc1"><h2 class="fw-bold">{stats['total']}</h2><p class="mb-0 small">Repondants</p></div></div>
          <div class="col-6 col-md-3"><div class="sc sc2"><h2 class="fw-bold">{stats['age_moyen']}</h2><p class="mb-0 small">Age moyen</p></div></div>
          <div class="col-6 col-md-3"><div class="sc sc3"><h2 class="fw-bold">{stats['tel_moyen']}h</h2><p class="mb-0 small">Moy. telephone</p></div></div>
          <div class="col-6 col-md-3"><div class="sc sc4"><h2 class="fw-bold">{stats['pc_moyen']}h</h2><p class="mb-0 small">Moy. ordinateur</p></div></div>
        </div>"""

    contenu = f"""
    <div class="hero">
      <h1 class="display-5 fw-bold">HabitNum</h1>
      <p class="lead">Analyse des habitudes numeriques des etudiants</p>
      <p class="opacity-75">Participez a notre enquete et decouvrez les tendances de votre generation.</p>
      <a href="/formulaire" class="btn btn-light btn-lg fw-bold mt-3 px-5">Participer a l'enquete</a>
    </div>
    {stats_html}
    <div class="row g-4">
      <div class="col-md-4"><div class="card p-4 h-100 d-flex flex-column">
        <h5 class="fw-bold text-center">Formulaire</h5>
        <p class="text-muted text-center">Repondez aux questions sur vos habitudes numeriques.</p>
        <a href="/formulaire" class="btn btn-primary mt-auto">Repondre</a>
      </div></div>
      <div class="col-md-4"><div class="card p-4 h-100 d-flex flex-column">
        <h5 class="fw-bold text-center">Analyse</h5>
        <p class="text-muted text-center">Consultez les statistiques et graphiques descriptifs.</p>
        <a href="/analyse" class="btn btn-primary mt-auto">Voir l'analyse</a>
      </div></div>
      <div class="col-md-4"><div class="card p-4 h-100 d-flex flex-column">
        <h5 class="fw-bold text-center">Export CSV</h5>
        <p class="text-muted text-center">Telechargez toutes les donnees au format CSV.</p>
        <a href="/export_csv" class="btn btn-primary mt-auto">Telecharger</a>
      </div></div>
    </div>"""

    return base_html("Accueil", contenu)


@app.route("/formulaire", methods=["GET", "POST"])
def formulaire():
    erreurs = []

    if request.method == "POST":
        try:
            age        = int(request.form.get("age", 0))
            niveau     = request.form.get("niveau", "").strip()
            heures_tel = float(request.form.get("heures_telephone", 0))
            heures_pc  = float(request.form.get("heures_ordinateur", 0))
            reseau     = request.form.get("reseau_prefere", "").strip()
            activite   = request.form.get("activite_principale", "").strip()
            appareil   = request.form.get("appareil_principal", "").strip()
            connexion  = request.form.get("connexion_internet", "").strip()

            if not (15 <= age <= 35):
                erreurs.append("L'age doit etre entre 15 et 35 ans.")
            if not niveau:
                erreurs.append("Veuillez indiquer votre niveau d'etudes.")
            if not (0 <= heures_tel <= 24):
                erreurs.append("Les heures de telephone doivent etre entre 0 et 24.")
            if not (0 <= heures_pc <= 24):
                erreurs.append("Les heures d'ordinateur doivent etre entre 0 et 24.")
            if heures_tel + heures_pc > 24:
                erreurs.append("Le total des heures ne peut pas depasser 24h.")
            if not reseau:
                erreurs.append("Veuillez choisir un reseau social.")

            if not erreurs:
                empreinte = generer_empreinte(age, niveau, heures_tel, heures_pc, reseau)
                if doublon_existe(empreinte):
                    erreurs.append("Une reponse similaire existe deja.")
                else:
                    conn = get_db()
                    conn.execute("""
                        INSERT INTO reponses
                        (date,age,niveau,heures_telephone,heures_ordinateur,
                         reseau_prefere,activite_principale,appareil_principal,
                         connexion_internet,empreinte)
                        VALUES (?,?,?,?,?,?,?,?,?,?)
                    """, (datetime.now().strftime("%Y-%m-%d %H:%M"),
                          age, niveau, heures_tel, heures_pc,
                          reseau, activite, appareil, connexion, empreinte))
                    conn.commit()
                    conn.close()
                    return redirect(url_for("analyse"))

        except (ValueError, TypeError):
            erreurs.append("Donnees invalides. Veuillez remplir correctement le formulaire.")

    erreurs_html = ""
    if erreurs:
        items = "".join(f"<li>{e}</li>" for e in erreurs)
        erreurs_html = f'<div class="alert alert-danger"><ul class="mb-0">{items}</ul></div>'

    contenu = f"""
    <div class="row justify-content-center">
      <div class="col-md-8">
        <div class="card p-4">
          <h3 class="mb-1 fw-bold">Enquete sur les habitudes numeriques</h3>
          <p class="text-muted mb-4">Les champs marques d'un * sont obligatoires.</p>
          {erreurs_html}
          <form method="POST" action="/formulaire">
            <h6 class="fw-bold text-uppercase text-muted mb-3">Informations personnelles</h6>
            <div class="row g-3 mb-3">
              <div class="col-md-6">
                <label class="form-label fw-semibold">Age *</label>
                <input type="number" name="age" class="form-control" placeholder="Ex: 20" min="15" max="35" required/>
              </div>
              <div class="col-md-6">
                <label class="form-label fw-semibold">Niveau d'etudes *</label>
                <select name="niveau" class="form-select" required>
                  <option value="">-- Choisir --</option>
                  <option>Licence 1</option><option>Licence 2</option><option>Licence 3</option>
                  <option>Master 1</option><option>Master 2</option><option>Doctorat</option>
                </select>
              </div>
            </div>
            <hr class="my-4"/>
            <h6 class="fw-bold text-uppercase text-muted mb-3">Temps d'utilisation quotidien</h6>
            <div class="row g-3 mb-3">
              <div class="col-md-6">
                <label class="form-label fw-semibold">Heures/jour sur le telephone *</label>
                <input type="number" name="heures_telephone" class="form-control" placeholder="Ex: 4.5" min="0" max="24" step="0.5" required/>
              </div>
              <div class="col-md-6">
                <label class="form-label fw-semibold">Heures/jour sur l'ordinateur *</label>
                <input type="number" name="heures_ordinateur" class="form-control" placeholder="Ex: 3" min="0" max="24" step="0.5" required/>
              </div>
            </div>
            <hr class="my-4"/>
            <h6 class="fw-bold text-uppercase text-muted mb-3">Preferences numeriques</h6>
            <div class="row g-3 mb-3">
              <div class="col-md-6">
                <label class="form-label fw-semibold">Reseau social prefere *</label>
                <select name="reseau_prefere" class="form-select" required>
                  <option value="">-- Choisir --</option>
                  <option>WhatsApp</option><option>TikTok</option><option>Instagram</option>
                  <option>Facebook</option><option>YouTube</option><option>Twitter/X</option>
                  <option>Snapchat</option><option>LinkedIn</option>
                </select>
              </div>
              <div class="col-md-6">
                <label class="form-label fw-semibold">Appareil principal</label>
                <select name="appareil_principal" class="form-select">
                  <option value="">-- Choisir --</option>
                  <option>Smartphone Android</option><option>Smartphone iPhone</option>
                  <option>Ordinateur portable</option><option>Ordinateur fixe</option>
                  <option>Tablette</option>
                </select>
              </div>
            </div>
            <div class="row g-3 mb-3">
              <div class="col-md-6">
                <label class="form-label fw-semibold">Activite principale en ligne</label>
                <select name="activite_principale" class="form-select">
                  <option value="">-- Choisir --</option>
                  <option>Etudes / Recherche</option><option>Divertissement</option>
                  <option>Communication</option><option>Jeux video</option>
                  <option>Travail / Freelance</option><option>Shopping en ligne</option>
                </select>
              </div>
              <div class="col-md-6">
                <label class="form-label fw-semibold">Type de connexion principale</label>
                <select name="connexion_internet" class="form-select">
                  <option value="">-- Choisir --</option>
                  <option>WiFi domicile</option><option>Data mobile (4G/5G)</option>
                  <option>WiFi universite</option><option>Connexion partagee</option>
                </select>
              </div>
            </div>
            <button type="submit" class="btn btn-primary w-100 py-3 fw-bold mt-3">
              Soumettre mes reponses
            </button>
          </form>
        </div>
      </div>
    </div>"""

    return base_html("Formulaire", contenu)


@app.route("/analyse")
def analyse():
    donnees = charger_donnees()
    stats   = analyser_donnees(donnees)

    if not stats:
        contenu = """
        <h3 class="fw-bold mb-4">Analyse descriptive des donnees</h3>
        <div class="alert alert-info">Aucune donnee. <a href="/formulaire" class="alert-link">Soyez le premier a repondre !</a></div>"""
        return base_html("Analyse", contenu)

    rl = json.dumps(list(stats["freq_reseaux"].keys()))
    rv = json.dumps(list(stats["freq_reseaux"].values()))
    nl = json.dumps(list(stats["freq_niveaux"].keys()))
    nv = json.dumps(list(stats["freq_niveaux"].values()))
    al = json.dumps(list(stats["freq_appareils"].keys()))
    av = json.dumps(list(stats["freq_appareils"].values()))
    cl = json.dumps(list(stats["freq_connexions"].keys()))
    cv = json.dumps(list(stats["freq_connexions"].values()))
    tl = json.dumps(stats["tel_list"])
    pl = json.dumps(stats["pc_list"])
    nu = json.dumps(stats["niveaux_uniq"])
    tn = json.dumps(stats["tel_par_niveau"])
    pn = json.dumps(stats["pc_par_niveau"])

    g_app  = f'<div class="col-md-6"><div class="card p-4"><h5 class="fw-bold mb-3">Appareils principaux</h5><canvas id="cApp"></canvas></div></div>' if stats["freq_appareils"] else ""
    g_conn = f'<div class="col-md-6"><div class="card p-4"><h5 class="fw-bold mb-3">Types de connexion</h5><canvas id="cConn"></canvas></div></div>' if stats["freq_connexions"] else ""
    js_app  = f'new Chart(document.getElementById("cApp"),{{type:"pie",data:{{labels:{al},datasets:[{{data:{av},backgroundColor:C}}]}},options:{{plugins:{{legend:{{position:"bottom"}}}}}}}});' if stats["freq_appareils"] else ""
    js_conn = f'new Chart(document.getElementById("cConn"),{{type:"bar",data:{{labels:{cl},datasets:[{{label:"Etudiants",data:{cv},backgroundColor:"#11998e",borderRadius:8}}]}},options:{{plugins:{{legend:{{display:false}}}}}}}});' if stats["freq_connexions"] else ""

    contenu = f"""
    <h3 class="fw-bold mb-4">Analyse descriptive des donnees</h3>
    <div class="row g-3 mb-4">
      <div class="col-6 col-md-2"><div class="sc sc1"><h3 class="fw-bold">{stats['total']}</h3><p class="mb-0 small">Repondants</p></div></div>
      <div class="col-6 col-md-2"><div class="sc sc2"><h3 class="fw-bold">{stats['age_moyen']}</h3><p class="mb-0 small">Age moyen</p></div></div>
      <div class="col-6 col-md-2"><div class="sc sc3"><h3 class="fw-bold">{stats['tel_moyen']}h</h3><p class="mb-0 small">Moy. telephone</p></div></div>
      <div class="col-6 col-md-2"><div class="sc sc4"><h3 class="fw-bold">{stats['pc_moyen']}h</h3><p class="mb-0 small">Moy. ordinateur</p></div></div>
      <div class="col-6 col-md-2"><div class="sc" style="background:linear-gradient(135deg,#11998e,#38ef7d)"><h3 class="fw-bold">{stats['total_num_moyen']}h</h3><p class="mb-0 small">Total num./jour</p></div></div>
      <div class="col-6 col-md-2"><div class="sc" style="background:linear-gradient(135deg,#f64f59,#c471ed)"><h3 class="fw-bold">{stats['age_ecart']}</h3><p class="mb-0 small">Ecart-type age</p></div></div>
    </div>
    <div class="row g-4 mb-4">
      <div class="col-md-6"><div class="card p-4"><h5 class="fw-bold mb-3">Reseaux sociaux preferes</h5><canvas id="cRes"></canvas></div></div>
      <div class="col-md-6"><div class="card p-4"><h5 class="fw-bold mb-3">Repartition par niveau</h5><canvas id="cNiv"></canvas></div></div>
    </div>
    <div class="row g-4 mb-4">
      <div class="col-md-6"><div class="card p-4"><h5 class="fw-bold mb-3">Telephone vs Ordinateur</h5><canvas id="cScat"></canvas></div></div>
      <div class="col-md-6"><div class="card p-4"><h5 class="fw-bold mb-3">Tel vs PC par niveau</h5><canvas id="cNivComp"></canvas></div></div>
    </div>
    <div class="row g-4 mb-4">{g_app}{g_conn}</div>
    <div class="card p-4">
      <h5 class="fw-bold mb-3">Resume de l'analyse</h5>
      <div class="row g-3">
        <div class="col-md-6">
          <ul class="list-group list-group-flush">
            <li class="list-group-item">Repondants : <strong>{stats['total']}</strong></li>
            <li class="list-group-item">Age moyen : <strong>{stats['age_moyen']} ans</strong> (min: {stats['age_min']}, max: {stats['age_max']})</li>
            <li class="list-group-item">Ecart-type age : <strong>{stats['age_ecart']}</strong></li>
            <li class="list-group-item">Reseau dominant : <strong>{stats['reseau_dominant']}</strong></li>
          </ul>
        </div>
        <div class="col-md-6">
          <ul class="list-group list-group-flush">
            <li class="list-group-item">Moy. telephone : <strong>{stats['tel_moyen']}h/jour</strong> (max: {stats['tel_max']}h)</li>
            <li class="list-group-item">Moy. ordinateur : <strong>{stats['pc_moyen']}h/jour</strong> (max: {stats['pc_max']}h)</li>
            <li class="list-group-item">Total numerique moyen : <strong>{stats['total_num_moyen']}h/jour</strong></li>
            <li class="list-group-item">Total numerique max : <strong>{stats['total_num_max']}h/jour</strong></li>
          </ul>
        </div>
      </div>
    </div>
    <script>
    const C = ['#667eea','#764ba2','#f64f59','#c471ed','#12c2e9','#f7971e','#56ab2f','#11998e'];
    new Chart(document.getElementById('cRes'),{{type:'doughnut',data:{{labels:{rl},datasets:[{{data:{rv},backgroundColor:C}}]}},options:{{plugins:{{legend:{{position:'bottom'}}}}}}}});
    new Chart(document.getElementById('cNiv'),{{type:'bar',data:{{labels:{nl},datasets:[{{label:'Etudiants',data:{nv},backgroundColor:'#667eea',borderRadius:8}}]}},options:{{plugins:{{legend:{{display:false}}}}}}}});
    new Chart(document.getElementById('cScat'),{{type:'scatter',data:{{datasets:[{{label:'Tel vs PC',data:{tl}.map((t,i)=>({{x:t,y:{pl}[i]}})),backgroundColor:'#667eea'}}]}},options:{{scales:{{x:{{title:{{display:true,text:'Tel (h)'}}}},y:{{title:{{display:true,text:'PC (h)'}}}}}}}}}}));
    new Chart(document.getElementById('cNivComp'),{{type:'bar',data:{{labels:{nu},datasets:[{{label:'Telephone (h)',data:{tn},backgroundColor:'#667eea',borderRadius:6}},{{label:'Ordinateur (h)',data:{pn},backgroundColor:'#f7971e',borderRadius:6}}]}},options:{{plugins:{{legend:{{position:'bottom'}}}}}}}});
    {js_app}
    {js_conn}
    </script>"""

    return base_html("Analyse", contenu)


@app.route("/donnees")
def voir_donnees():
    donnees = charger_donnees()

    if not donnees:
        contenu = """
        <h3 class="fw-bold mb-4">Donnees collectees</h3>
        <div class="alert alert-info">Aucune donnee. <a href="/formulaire" class="alert-link">Participez !</a></div>"""
        return base_html("Donnees", contenu)

    lignes = ""
    for d in donnees:
        lignes += f"""<tr>
          <td>{d['id']}</td><td><small>{d['date']}</small></td><td>{d['age']}</td>
          <td>{d['niveau']}</td><td><strong>{d['heures_telephone']}h</strong></td>
          <td><strong>{d['heures_ordinateur']}h</strong></td>
          <td><span class="badge-r">{d['reseau_prefere']}</span></td>
          <td><small>{d['appareil_principal'] or '-'}</small></td>
          <td><small>{d['activite_principale'] or '-'}</small></td>
          <td><small>{d['connexion_internet'] or '-'}</small></td>
        </tr>"""

    contenu = f"""
    <div class="d-flex justify-content-between align-items-center mb-4">
      <h3 class="fw-bold mb-0">Donnees collectees</h3>
      <a href="/export_csv" class="btn btn-primary fw-bold">Telecharger CSV</a>
    </div>
    <div class="card p-3">
      <div class="table-responsive">
        <table class="table table-hover align-middle">
          <thead class="table-dark">
            <tr><th>#</th><th>Date</th><th>Age</th><th>Niveau</th><th>Tel</th><th>PC</th><th>Reseau</th><th>Appareil</th><th>Activite</th><th>Connexion</th></tr>
          </thead>
          <tbody>{lignes}</tbody>
        </table>
      </div>
      <p class="text-muted mt-2">Total : <strong>{len(donnees)}</strong> reponse(s)</p>
    </div>"""

    return base_html("Donnees", contenu)


@app.route("/export_csv")
def export_csv():
    donnees = charger_donnees()
    if not donnees:
        return redirect(url_for("voir_donnees"))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID","Date","Age","Niveau","Heures telephone","Heures ordinateur",
                     "Reseau prefere","Activite principale","Appareil principal","Connexion internet"])
    for d in donnees:
        writer.writerow([d["id"],d["date"],d["age"],d["niveau"],
                         d["heures_telephone"],d["heures_ordinateur"],
                         d["reseau_prefere"],d["activite_principale"],
                         d["appareil_principal"],d["connexion_internet"]])
    output.seek(0)
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=habitnum_donnees.csv"})


# ---------------------------------------------------
# Lancement
# ---------------------------------------------------

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host="0.0.0.0", port=port)
