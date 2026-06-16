# Taxi Brousse 3D

Jeu de survie en 3D inspiré des routes malgaches. Vous conduisez un taxi brousse (van) depuis un point de départ jusqu'à une destination, en évitant des bandits et des obstacles posés sur la route. Plusieurs itinéraires sont disponibles — à vous de choisir le meilleur chemin.

---

## Objectif du jeu

Conduire le van depuis le **Point A** (départ) jusqu'au **Point B** (arrivée) sans vous faire voler.

- Les **bandits** patrouillent sur la route et vous attaquent si vous vous approchez trop près.
- Des **rochers** et obstacles sont posés aléatoirement sur le chemin.
- Chaque collision vous fait perdre de la vie. Si votre vie tombe à 0 %, c'est **Game Over**.
- **3 itinéraires** différents mènent à la destination — choisissez celui qui vous semble le plus sûr.

---

## Fonctionnalités

| Fonctionnalité | Description |
|---|---|
| Réseau routier 3D | Routes réelles de `autoroute.glb` utilisées pour la conduite |
| Véhicule jouable | Van conduit par le joueur, physique arcade (accélération, friction, virage) |
| Direction corrigée | La tête du van avance en avant quand on appuie sur W/↑ |
| 3 itinéraires | Gauche, Centre, Droite — tous mènent au point B |
| Lignes de bordure | Bandes rouge/blanc tracées sur les bords réels de `autoroute.glb` (extraction géométrique) |
| Système de vie | 100 % au départ. Collisions → perte de vie (cooldown de 2 s entre chaque dégât) |
| Collisions bordures | Franchir la ligne discontinue = -10 % de vie |
| Obstacles aléatoires | Rochers placés au hasard sur la chaussée (-10 % par collision) |
| Bandits | 5 personnages au sol qui patrouillent et foncent sur le van (-20 % par collision) |
| Caméra chase | Caméra qui suit le van avec zoom variable |
| Boutons vues caméra | 4 vues : Suivi Auto, Vue Arriere, Vue Gauche, Vue Droite (côté gauche) |
| Zoom caméra | Touches `=`/`+` (zoom avant) et `-` (zoom arrière) — boutons Vue Z+/Z- |
| Minimap | Vue globale de la carte en haut à droite de l'écran |
| Rotation minimap | 4 boutons bas-droite : +20°, +45°, +90°, +180° |
| Zoom minimap | Boutons Carte Z+ / Carte Z- pour agrandir ou réduire la minimap |
| HUD | Barre de santé (verte → rouge), pourcentage de vie, instructions |
| Game Over | Écran rouge si la vie atteint 0 % |
| Victoire | Écran vert à l'arrivée au Point B |
| Redémarrage | Recommencer sans relancer le programme |

---

## Prérequis

- **Python** 3.9 ou supérieur
- **pip** (gestionnaire de paquets Python)
- **Système d'exploitation** : Linux, macOS ou Windows
- Carte graphique compatible OpenGL (tout GPU moderne suffit)

---

## Installation

### 1. Cloner ou copier le projet

Placer le dossier du projet sur votre machine. La structure doit ressembler à ceci :

```
sprinter_passenger_3d_game/
└── models/
    ├── main.py
    ├── requirements.txt
    ├── README.md
    └── mymodel/
        ├── autoroute.glb
        ├── van.glb
        ├── thief1.glb
        ├── thief2.glb
        ├── thief_reversed_walk.glb
        ├── stone.glb
        └── stone_rockpart6.glb
```

### 2. Créer un environnement virtuel (recommandé)

```bash
cd sprinter_passenger_3d_game/models
python3 -m venv venv
```

### 3. Activer l'environnement virtuel

**Linux / macOS :**
```bash
source venv/bin/activate
```

**Windows (PowerShell) :**
```powershell
venv\Scripts\Activate.ps1
```

**Windows (CMD) :**
```cmd
venv\Scripts\activate.bat
```

### 4. Installer les dépendances

```bash
pip install -r requirements.txt
```

> **Note importante :** Après l'installation de `panda3d-gltf`, un patch correctif est nécessaire pour charger les modèles GLB animés. Ce patch est déjà appliqué dans ce projet si vous utilisez le dossier `venv/` fourni. Si vous réinstallez dans un nouvel environnement, le jeu fonctionnera quand même mais les personnages bandits pourraient ne pas se charger (des boîtes de substitution apparaîtront à la place).

---

## Lancement du jeu

```bash
# Depuis le dossier models/
source venv/bin/activate      # Linux/macOS
python main.py
```

ou directement sans activer le venv :

```bash
./venv/bin/python main.py     # Linux/macOS
venv\Scripts\python main.py   # Windows
```

Le chargement initial prend environ **10 à 15 secondes** (chargement des modèles 3D).

---

## Commandes clavier

| Touche | Action |
|---|---|
| `↑` ou `W` | Accélérer — la tête du van avance en avant |
| `↓` ou `S` | Reculer (marche arrière) |
| `←` ou `A` | Virer à gauche |
| `→` ou `D` | Virer à droite |
| `R` | Recommencer la partie |
| `Échap` | Quitter le jeu |

> Le van doit être en mouvement pour pouvoir virer. Les flèches de direction n'ont d'effet sur la direction que si le van roule.

---

## Boutons de contrôle à l'écran

### Vues caméra (côté gauche de l'écran)

Ces boutons changent l'angle de la caméra autour du van en temps réel :

| Bouton | Vue |
|---|---|
| **Suivi Auto** | Caméra derrière le van (vue de suivi, défaut) |
| **Vue Arriere** | Caméra devant le van, regardant vers l'arrière |
| **Vue Gauche** | Caméra sur le côté gauche du van |
| **Vue Droite** | Caméra sur le côté droit du van |

> La caméra suit toujours les déplacements du van. Appuyer sur **Suivi Auto** ou `R` (redémarrer) remet la vue à la position par défaut.

### Rotation et zoom de la minimap (coin bas-droite)

| Bouton | Effet |
|---|---|
| **Carte +20** | Rotation minimap +20° |
| **Carte +45** | Rotation minimap +45° |
| **Carte +90** | Rotation minimap +90° |
| **Carte +180** | Rotation minimap +180° |
| **Carte Z+** | Zoom avant sur la minimap (champ plus petit = vue plus détaillée) |
| **Carte Z-** | Zoom arrière sur la minimap (champ plus grand = vue plus globale) |

> Les rotations sont cumulatives. Recommencer (`R`) ne réinitialise pas la rotation ni le zoom de la carte.

### Zoom de la caméra principale

| Touche / Bouton | Effet |
|---|---|
| `=` ou `+` | Zoom avant (caméra se rapproche du van) |
| `-` | Zoom arrière (caméra s'éloigne du van) |
| **Vue Z+** (bouton) | Même que `=` |
| **Vue Z-** (bouton) | Même que `-` |

> La distance de zoom est réinitialisée à 12 unités après un redémarrage (`R`).

---

## Règles du jeu

| Événement | Effet sur la vie |
|---|---|
| Franchir la ligne discontinue (bordure rouge/blanc) | -10 % |
| Collision avec un rocher/obstacle | -10 % |
| Contact avec un bandit | -20 % |
| Vie à 0 % | **Game Over** |
| Arrivée au Point B | **Victoire** |

- Un **cooldown de 2 secondes** empêche les dégâts répétés en rafale.
- Les **lignes discontinues rouge/blanc** marquent visuellement la limite de chaque chaussée — restez entre les deux bandes pour ne pas perdre de vie.
- Appuyez sur `R` à tout moment pour recommencer, même en cours de partie.

---

## Stratégie et astuces

- **3 itinéraires** sont disponibles à chaque intersection : gauche, centre, droite. Regardez la minimap (coin haut-droit) pour anticiper les bandits.
- Les bandits **attaquent** quand ils vous détectent à moins de 15 unités — gardez vos distances.
- Si un bandit vous bloque, tentez de **changer d'itinéraire** à la prochaine intersection.
- La **marche arrière** est possible pour reculer et choisir une autre voie.

---

## Lignes de bordure de route

Les bandes rouge/blanc marquent visuellement la limite de jeu de la **route principale nord-sud** (`ROUTE_RIGHT`) — là où le van commence et où les murs de collision invisibles sont placés.

| Couleur | Signification |
|---|---|
| Rouge | Premier tiret de chaque paire |
| Blanc | Second tiret — ensemble ils forment la bordure visible |

- Les tirets font 1,8 u de long avec 0,9 u d'intervalle ; ils sont placés à **±3,5 u** de l'axe central de la route principale.
- **Franchir ces lignes** = collision avec un mur de bordure → **-10 % de vie**.
- Seule la route principale est marquée. Les routes alternatives (centre, gauche) ne portent pas de marquage visible car leurs bords exacts dans `autoroute.glb` n'ont pas encore été calibrés.

> **Note technique :** Le modèle `autoroute.glb` contient une ville entière (trottoirs, bâtiments, herbe…) tous au même niveau z que la chaussée. Toute tentative de détecter automatiquement les bords de route par analyse de sommets génère des faux positifs couvrant toute la scène. Le marquage manuel sur `ROUTE_RIGHT` est la solution la plus fiable à ce stade.

---

## Architecture technique

| Fichier / Dossier | Rôle |
|---|---|
| `main.py` | Code source principal du jeu (classe `TaxiBrousse`) |
| `requirements.txt` | Liste des dépendances Python |
| `mymodel/autoroute.glb` | Modèle 3D de la route principale |
| `mymodel/van.glb` | Modèle 3D du taxi brousse (joueur) |
| `mymodel/thief1.glb` | Modèle 3D bandit 1 |
| `mymodel/thief2.glb` | Modèle 3D bandit 2 |
| `mymodel/thief_reversed_walk.glb` | Modèle 3D bandit 3 |
| `mymodel/stone.glb` | Obstacle rocher (petit) |
| `mymodel/stone_rockpart6.glb` | Obstacle rocher (grand) |

**Moteur :** [Panda3D](https://www.panda3d.org/) 1.10.16  
**Chargeur GLB :** panda3d-gltf 1.3.0  
**Langage :** Python 3.10+

---

## Dépannage

**Le jeu ne démarre pas :**
- Vérifiez que le venv est activé et que `pip install -r requirements.txt` a été exécuté.
- Assurez-vous d'être dans le dossier `models/` au moment de lancer `python main.py`.

**Les bandits apparaissent comme des boîtes orange :**
- Les modèles GLB animés nécessitent un patch du module `panda3d-gltf`. Copiez le dossier `venv/` du projet original plutôt que de réinstaller depuis zéro.

**Performances lentes / saccades :**
- Fermez les autres applications gourmandes en ressources.
- Panda3D utilise OpenGL — assurez-vous que les pilotes de votre carte graphique sont à jour.

**Écran noir au démarrage :**
- Patientez 10 à 15 secondes, le chargement des modèles 3D prend du temps.
