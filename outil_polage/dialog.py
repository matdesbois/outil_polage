from pathlib import Path

from qgis.PyQt.QtCore import QThread, pyqtSignal, Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .core.enseigne import charger_enseignes, indexer_enseignes, rapprocher_enseigne
from .core.excel_import import lire_tableur
from .core.geocode import CacheGeocodage, MoteurGeocodage, appliquer_geocodage, corriger_point
from .core.mapping import appliquer_mapping, controler_import, mapping_complet, proposer_mapping
from .core.matching import charger_codata, charger_poles, rapprocher_lot
from .core.models import CHAMPS_SOURCE
from .core.scoring import noter_lot
from .core.thresholds import charger_seuils
from .db import ConnexionPostgis
from .layers import charger_couche_postgis, remplacer_couche_source
from .map_tools import OutilCorrectionPoint
from .settings import SEUILS, charger_config_locale, tables_manquantes


class FilGeocodage(QThread):
    progression = pyqtSignal(int, int, str)
    termine = pyqtSignal()
    echec = pyqtSignal(str)

    def __init__(self, moteur, magasins, pause_event, stop_event):
        super().__init__()
        self.moteur = moteur
        self.magasins = magasins
        self.pause_event = pause_event
        self.stop_event = stop_event

    def run(self):
        try:
            total = len(self.magasins)
            for i, magasin in enumerate(self.magasins, start=1):
                if self.stop_event.is_set():
                    break
                while self.pause_event.is_set() and not self.stop_event.is_set():
                    self.msleep(100)
                if magasin.point_corrige and magasin.a_un_point():
                    self.progression.emit(i, total, magasin.id_source)
                    continue
                if magasin.a_un_point() and magasin.source_geocodage:
                    self.progression.emit(i, total, magasin.id_source)
                    continue
                resultat = self.moteur.geocoder_magasin(
                    magasin, self.pause_event, self.stop_event
                )
                appliquer_geocodage(magasin, resultat)
                self.progression.emit(i, total, magasin.id_source)
            self.termine.emit()
        except Exception as exc:
            self.echec.emit(str(exc))


class DialoguePolage(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.setWindowTitle("Outil de pôlage")
        self.resize(980, 680)
        self.config = charger_config_locale()
        self.seuils = charger_seuils(SEUILS)
        self.colonnes = []
        self.lignes = []
        self.magasins = []
        self.enseignes = []
        self.codata = []
        self.poles = []
        self.outil_point = None
        self.fil = None
        self._pause = None
        self._stop = None
        self._index_selection = None
        self._construire()

    def _construire(self):
        layout = QVBoxLayout(self)
        self.onglets = QTabWidget()
        self.onglets.addTab(self._onglet_config(), "Connexion")
        self.onglets.addTab(self._onglet_import(), "Import")
        self.onglets.addTab(self._onglet_mapping(), "Colonnes")
        self.onglets.addTab(self._onglet_controle(), "Contrôle")
        self.onglets.addTab(self._onglet_geocodage(), "Géocodage")
        self.onglets.addTab(self._onglet_carte(), "Carte")
        self.onglets.addTab(self._onglet_rapprochement(), "Rapprochement")
        self.onglets.addTab(self._onglet_relecture(), "Relecture")
        self.onglets.addTab(self._onglet_resultat(), "Résultat")
        layout.addWidget(self.onglets)
        self.journal = QLabel("Renseigner la connexion et les noms de tables, puis importer une source.")
        layout.addWidget(self.journal)

    def _onglet_config(self):
        w = QWidget()
        form = QFormLayout(w)
        c = self.config["connexion"]
        self.champ_hote = QLineEdit(c.get("hote") or "")
        self.champ_port = QSpinBox()
        self.champ_port.setRange(1, 65535)
        self.champ_port.setValue(int(c.get("port") or 5432))
        self.champ_base = QLineEdit(c.get("base") or "")
        self.champ_user = QLineEdit(c.get("utilisateur") or "")
        self.champ_mdp = QLineEdit(c.get("mot_de_passe") or "")
        self.champ_mdp.setEchoMode(QLineEdit.Password)
        self.champ_schema = QLineEdit(c.get("schema") or "")
        t = self.config["tables"]
        self.champ_enseigne = QLineEdit(t.get("enseigne") or "")
        self.champ_codata = QLineEdit(t.get("codata") or "")
        self.champ_poles = QLineEdit(t.get("poles") or "")
        self.champ_resultats = QLineEdit(t.get("resultats") or "")
        self.chk_ban = QCheckBox("Utiliser la BAN")
        self.chk_ban.setChecked(True)
        self.chk_osm = QCheckBox("Utiliser Nominatim public (OSM)")
        self.chk_osm.setChecked(True)
        form.addRow("Hôte", self.champ_hote)
        form.addRow("Port", self.champ_port)
        form.addRow("Base", self.champ_base)
        form.addRow("Utilisateur", self.champ_user)
        form.addRow("Mot de passe", self.champ_mdp)
        form.addRow("Schéma", self.champ_schema)
        form.addRow("Table enseigne", self.champ_enseigne)
        form.addRow("Table Codata (points)", self.champ_codata)
        form.addRow("Table pôles / sous-pôles (points)", self.champ_poles)
        form.addRow("Table de résultats", self.champ_resultats)
        form.addRow(self.chk_ban)
        form.addRow(self.chk_osm)
        aide = QLabel(
            "Les noms réels seront fournis plus tard. Aucun secret n'est enregistré dans le dépôt. "
            "Les colonnes attendues sont décrites dans le README ; elles restent configurables dans config/connexion.example.json."
        )
        aide.setWordWrap(True)
        form.addRow(aide)
        btn = QPushButton("Enregistrer la configuration de session")
        btn.clicked.connect(self._sauver_config_session)
        form.addRow(btn)
        return w

    def _onglet_import(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        self.combo_source_type = QComboBox()
        self.combo_source_type.addItems(["Excel", "Requête PostGIS", "Table PostgreSQL"])
        self.champ_source_nom = QLineEdit("lot")
        self.champ_excel = QLineEdit()
        btn_fichier = QPushButton("Choisir un fichier Excel…")
        btn_fichier.clicked.connect(self._choisir_excel)
        self.champ_sql = QTextEdit()
        self.champ_sql.setPlaceholderText("SELECT ... lecture seule uniquement")
        self.champ_table_source = QLineEdit()
        btn_import = QPushButton("Lire la source")
        btn_import.clicked.connect(self._lire_source)
        layout.addWidget(QLabel("Type d'import"))
        layout.addWidget(self.combo_source_type)
        layout.addWidget(QLabel("Nom de source (Stackr, Procos, enseigne…)"))
        layout.addWidget(self.champ_source_nom)
        ligne = QHBoxLayout()
        ligne.addWidget(self.champ_excel)
        ligne.addWidget(btn_fichier)
        layout.addLayout(ligne)
        layout.addWidget(QLabel("Requête PostGIS"))
        layout.addWidget(self.champ_sql)
        layout.addWidget(QLabel("Table PostgreSQL source"))
        layout.addWidget(self.champ_table_source)
        layout.addWidget(btn_import)
        self.lbl_import = QLabel("Aucune source lue.")
        layout.addWidget(self.lbl_import)
        layout.addStretch()
        return w

    def _onglet_mapping(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(
            QLabel("Faire correspondre chaque champ attendu à une colonne de la source.")
        )
        self.combos_mapping = {}
        form = QFormLayout()
        libelles = {
            "id_source": "Identifiant source",
            "nom_magasin": "Nom du magasin",
            "adresse": "Adresse",
            "nom_enseigne": "Nom d'enseigne",
        }
        for champ in CHAMPS_SOURCE:
            combo = QComboBox()
            self.combos_mapping[champ] = combo
            form.addRow(libelles[champ], combo)
        layout.addLayout(form)
        btn = QPushButton("Appliquer la correspondance")
        btn.clicked.connect(self._appliquer_mapping)
        layout.addWidget(btn)
        layout.addStretch()
        return w

    def _onglet_controle(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        self.table_controle = QTableWidget(0, 3)
        self.table_controle.setHorizontalHeaderLabels(["Ligne", "Identifiant", "Alertes"])
        self.table_controle.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        btn = QPushButton("Contrôler l'import et rapprocher les enseignes")
        btn.clicked.connect(self._controler)
        layout.addWidget(btn)
        layout.addWidget(self.table_controle)
        return w

    def _onglet_geocodage(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        self.barre_geo = QProgressBar()
        self.lbl_geo = QLabel("Géocodage BAN puis OSM, avec cache, pause et reprise.")
        boutons = QHBoxLayout()
        self.btn_geo = QPushButton("Lancer")
        self.btn_pause = QPushButton("Pause")
        self.btn_reprise = QPushButton("Reprendre")
        self.btn_stop = QPushButton("Arrêter")
        self.btn_geo.clicked.connect(self._lancer_geocodage)
        self.btn_pause.clicked.connect(self._pause_geocodage)
        self.btn_reprise.clicked.connect(self._reprendre_geocodage)
        self.btn_stop.clicked.connect(self._stop_geocodage)
        for b in (self.btn_geo, self.btn_pause, self.btn_reprise, self.btn_stop):
            boutons.addWidget(b)
        layout.addWidget(self.lbl_geo)
        layout.addWidget(self.barre_geo)
        layout.addLayout(boutons)
        self.table_geo = QTableWidget(0, 6)
        self.table_geo.setHorizontalHeaderLabels(
            ["id", "adresse", "lon", "lat", "source", "précision"]
        )
        self.table_geo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table_geo)
        return w

    def _onglet_carte(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(
            QLabel(
                "Afficher les points, sélectionner une ligne, puis cliquer sur la carte pour corriger le point."
            )
        )
        self.table_carte = QTableWidget(0, 4)
        self.table_carte.setHorizontalHeaderLabels(["id", "magasin", "lon", "lat"])
        self.table_carte.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_carte.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_carte.itemSelectionChanged.connect(self._selection_carte)
        boutons = QHBoxLayout()
        btn_couches = QPushButton("Afficher les couches")
        btn_corriger = QPushButton("Corriger le point sélectionné")
        btn_sync = QPushButton("Reprendre les géométries de la couche")
        btn_couches.clicked.connect(self._afficher_couches)
        btn_corriger.clicked.connect(self._activer_correction)
        btn_sync.clicked.connect(self._sync_couche)
        boutons.addWidget(btn_couches)
        boutons.addWidget(btn_corriger)
        boutons.addWidget(btn_sync)
        layout.addLayout(boutons)
        layout.addWidget(self.table_carte)
        return w

    def _onglet_rapprochement(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        btn = QPushButton("Lancer le rapprochement Codata puis pôles")
        btn.clicked.connect(self._rapprocher)
        self.table_match = QTableWidget(0, 7)
        self.table_match.setHorizontalHeaderLabels(
            ["id", "id_codata", "id_pole", "id_ss_pole", "type_pole", "origine", "conflit"]
        )
        self.table_match.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(btn)
        layout.addWidget(self.table_match)
        return w

    def _onglet_relecture(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        self.filtre_relecture = QComboBox()
        self.filtre_relecture.addItems(["tous", "a_revoir", "echec", "propose", "valide"])
        self.filtre_relecture.currentTextChanged.connect(self._rafraichir_relecture)
        self.table_relecture = QTableWidget(0, 8)
        self.table_relecture.setHorizontalHeaderLabels(
            ["id", "magasin", "id_pole", "id_ss_pole", "score", "motif", "statut", "conflit"]
        )
        self.table_relecture.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_relecture.setSelectionBehavior(QAbstractItemView.SelectRows)
        boutons = QHBoxLayout()
        btn_valider = QPushButton("Valider")
        btn_rejeter = QPushButton("Rejeter")
        btn_corriger = QPushButton("Corriger pôle / sous-pôle…")
        btn_valider.clicked.connect(lambda: self._statut_selection("valide"))
        btn_rejeter.clicked.connect(lambda: self._statut_selection("rejete"))
        btn_corriger.clicked.connect(self._corriger_pole)
        boutons.addWidget(btn_valider)
        boutons.addWidget(btn_rejeter)
        boutons.addWidget(btn_corriger)
        layout.addWidget(self.filtre_relecture)
        layout.addLayout(boutons)
        layout.addWidget(self.table_relecture)
        return w

    def _onglet_resultat(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(
            QLabel(
                "Écriture de la table de résultats uniquement. Les tables enseigne, Codata, pôles et métier ne sont pas modifiées."
            )
        )
        btn_creer = QPushButton("Créer la table de résultats si besoin")
        btn_ecrire = QPushButton("Écrire les résultats")
        btn_creer.clicked.connect(self._creer_resultats)
        btn_ecrire.clicked.connect(self._ecrire_resultats)
        layout.addWidget(btn_creer)
        layout.addWidget(btn_ecrire)
        self.lbl_resultat = QLabel("")
        layout.addWidget(self.lbl_resultat)
        layout.addStretch()
        return w

    def _sauver_config_session(self):
        self.config["connexion"].update(
            {
                "hote": self.champ_hote.text().strip(),
                "port": int(self.champ_port.value()),
                "base": self.champ_base.text().strip(),
                "utilisateur": self.champ_user.text().strip(),
                "mot_de_passe": self.champ_mdp.text(),
                "schema": self.champ_schema.text().strip(),
            }
        )
        self.config["tables"].update(
            {
                "enseigne": self.champ_enseigne.text().strip(),
                "codata": self.champ_codata.text().strip(),
                "poles": self.champ_poles.text().strip(),
                "resultats": self.champ_resultats.text().strip(),
            }
        )
        self.config["geocodage"]["utiliser_ban"] = self.chk_ban.isChecked()
        self.config["geocodage"]["utiliser_osm"] = self.chk_osm.isChecked()
        manquantes = tables_manquantes(self.config)
        if manquantes:
            self.journal.setText("Encore à renseigner : " + ", ".join(manquantes))
        else:
            self.journal.setText("Configuration de session enregistrée. Le mot de passe reste en mémoire seulement.")

    def _choisir_excel(self):
        chemin, _ = QFileDialog.getOpenFileName(
            self, "Fichier Excel", "", "Excel (*.xlsx *.xlsm);;CSV (*.csv)"
        )
        if chemin:
            self.champ_excel.setText(chemin)

    def _lire_source(self):
        self._sauver_config_session()
        try:
            kind = self.combo_source_type.currentText()
            if kind == "Excel":
                self.colonnes, self.lignes = lire_tableur(self.champ_excel.text().strip())
            else:
                db = ConnexionPostgis(self.config)
                db.connecter()
                try:
                    if kind == "Requête PostGIS":
                        self.colonnes, self.lignes = db.lire_requete(
                            self.champ_sql.toPlainText()
                        )
                    else:
                        table = self.champ_table_source.text().strip()
                        self.colonnes, self.lignes = db.lire_table(table)
                finally:
                    db.fermer()
        except Exception as exc:
            QMessageBox.warning(self, "Import", str(exc))
            return
        self._remplir_mapping()
        self.lbl_import.setText(f"{len(self.lignes)} ligne(s), colonnes : {', '.join(self.colonnes)}")
        self.onglets.setCurrentIndex(2)
        self.journal.setText("Source lue. Vérifier la correspondance de colonnes.")

    def _remplir_mapping(self):
        propose = proposer_mapping(self.colonnes)
        for champ, combo in self.combos_mapping.items():
            combo.clear()
            combo.addItem("")
            combo.addItems(self.colonnes)
            if propose.get(champ):
                combo.setCurrentText(propose[champ])

    def _appliquer_mapping(self):
        mapping = {champ: combo.currentText() for champ, combo in self.combos_mapping.items()}
        if not mapping_complet(mapping):
            QMessageBox.warning(self, "Colonnes", "Les quatre champs attendus doivent être associés.")
            return
        source = self.champ_source_nom.text().strip() or "lot"
        self.magasins = appliquer_mapping(self.lignes, mapping, source)
        self.onglets.setCurrentIndex(3)
        self.journal.setText(f"{len(self.magasins)} magasin(s) prêts pour le contrôle.")

    def _controler(self):
        if not self.magasins:
            QMessageBox.warning(self, "Contrôle", "Appliquer d'abord la correspondance de colonnes.")
            return
        try:
            self._charger_enseignes()
        except Exception as exc:
            QMessageBox.warning(self, "Enseigne", str(exc))
            return
        index = indexer_enseignes(self.enseignes)
        for magasin in self.magasins:
            magasin.alertes = []
            rapprocher_enseigne(magasin, index, self.enseignes)
        alertes = controler_import(self.magasins)
        for magasin in self.magasins:
            if not magasin.id_enseigne and "enseigne absente de la table" not in magasin.alertes:
                if magasin.nom_enseigne:
                    magasin.alertes.append("enseigne absente de la table")
        self.table_controle.setRowCount(0)
        for magasin in self.magasins:
            if not magasin.alertes:
                continue
            row = self.table_controle.rowCount()
            self.table_controle.insertRow(row)
            self.table_controle.setItem(row, 0, QTableWidgetItem(""))
            self.table_controle.setItem(row, 1, QTableWidgetItem(magasin.id_source))
            self.table_controle.setItem(row, 2, QTableWidgetItem(" ; ".join(magasin.alertes)))
        self.journal.setText(
            f"Contrôle : {len(alertes)} ligne(s) incomplète(s), "
            f"{sum(1 for m in self.magasins if not m.id_enseigne)} enseigne(s) non reconnue(s)."
        )

    def _charger_enseignes(self):
        table = (self.config.get("tables") or {}).get("enseigne") or ""
        if not table:
            raise ValueError("Renseigner le nom de la table enseigne.")
        db = ConnexionPostgis(self.config)
        db.connecter()
        try:
            _, lignes = db.lire_table(table)
        finally:
            db.fermer()
        cols = self.config.get("colonnes_enseigne") or {}
        self.enseignes = charger_enseignes(
            lignes, cols.get("id_enseigne", "id_enseigne"), cols.get("nom_enseigne", "nom_enseigne")
        )

    def _cache_path(self):
        from qgis.core import QgsApplication

        dossier = Path(QgsApplication.qgisSettingsDirPath()) / "outil_polage"
        dossier.mkdir(parents=True, exist_ok=True)
        return dossier / "cache_geocodage.sqlite"

    def _lancer_geocodage(self):
        if not self.magasins:
            QMessageBox.warning(self, "Géocodage", "Aucun magasin importé.")
            return
        if self.fil and self.fil.isRunning():
            return
        import threading

        self._pause = threading.Event()
        self._stop = threading.Event()
        cache = CacheGeocodage(self._cache_path())
        moteur = MoteurGeocodage(self.config, self.seuils, cache)
        self.fil = FilGeocodage(moteur, self.magasins, self._pause, self._stop)
        self.fil.progression.connect(self._progres_geo)
        self.fil.termine.connect(self._fin_geo)
        self.fil.echec.connect(lambda m: QMessageBox.warning(self, "Géocodage", m))
        self.barre_geo.setValue(0)
        self.fil.start()
        self.journal.setText("Géocodage en cours.")

    def _pause_geocodage(self):
        if self._pause:
            self._pause.set()
            self.journal.setText("Géocodage en pause.")

    def _reprendre_geocodage(self):
        if self._pause:
            self._pause.clear()
            self.journal.setText("Géocodage repris.")

    def _stop_geocodage(self):
        if self._stop:
            self._stop.set()
        if self._pause:
            self._pause.clear()
        self.journal.setText("Arrêt du géocodage demandé. Relancer reprend les lignes sans point.")

    def _progres_geo(self, i, total, ident):
        self.barre_geo.setMaximum(total)
        self.barre_geo.setValue(i)
        self.lbl_geo.setText(f"{i}/{total} — {ident}")

    def _fin_geo(self):
        self._rafraichir_geo()
        self._rafraichir_carte()
        self.journal.setText("Géocodage terminé ou interrompu. Les points déjà obtenus sont conservés.")

    def _rafraichir_geo(self):
        self.table_geo.setRowCount(0)
        for magasin in self.magasins:
            row = self.table_geo.rowCount()
            self.table_geo.insertRow(row)
            valeurs = [
                magasin.id_source,
                magasin.adresse,
                "" if magasin.lon is None else f"{magasin.lon:.6f}",
                "" if magasin.lat is None else f"{magasin.lat:.6f}",
                magasin.source_geocodage,
                magasin.precision_geocodage,
            ]
            for col, val in enumerate(valeurs):
                self.table_geo.setItem(row, col, QTableWidgetItem(val))

    def _rafraichir_carte(self):
        self.table_carte.setRowCount(0)
        for magasin in self.magasins:
            row = self.table_carte.rowCount()
            self.table_carte.insertRow(row)
            valeurs = [
                magasin.id_source,
                magasin.nom_magasin,
                "" if magasin.lon is None else f"{magasin.lon:.6f}",
                "" if magasin.lat is None else f"{magasin.lat:.6f}",
            ]
            for col, val in enumerate(valeurs):
                self.table_carte.setItem(row, col, QTableWidgetItem(val))

    def _selection_carte(self):
        rows = self.table_carte.selectionModel().selectedRows()
        self._index_selection = rows[0].row() if rows else None

    def _afficher_couches(self):
        try:
            remplacer_couche_source(self.magasins)
            tables = self.config.get("tables") or {}
            if tables.get("codata"):
                charger_couche_postgis(
                    self.config,
                    tables["codata"],
                    (self.config.get("colonnes_codata") or {}).get("geom", "geom"),
                    "Polage — Codata",
                )
            if tables.get("poles"):
                charger_couche_postgis(
                    self.config,
                    tables["poles"],
                    (self.config.get("colonnes_poles") or {}).get("geom", "geom"),
                    "Polage — pôles",
                )
            self.journal.setText("Couches affichées dans QGIS.")
        except Exception as exc:
            QMessageBox.warning(self, "Carte", str(exc))

    def _activer_correction(self):
        if self._index_selection is None:
            QMessageBox.warning(self, "Carte", "Sélectionner une ligne à corriger.")
            return
        canvas = self.iface.mapCanvas()
        self.outil_point = OutilCorrectionPoint(canvas)
        self.outil_point.point_choisi.connect(self._point_corrige)
        canvas.setMapTool(self.outil_point)
        self.journal.setText("Cliquer sur la carte pour poser le point corrigé.")

    def _point_corrige(self, lon, lat):
        if self._index_selection is None:
            return
        magasin = self.magasins[self._index_selection]
        corriger_point(magasin, lon, lat)
        self._rafraichir_carte()
        self._rafraichir_geo()
        remplacer_couche_source(self.magasins)
        self.journal.setText(f"Point corrigé pour {magasin.id_source}.")

    def _sync_couche(self):
        from qgis.core import QgsProject, QgsCoordinateReferenceSystem, QgsCoordinateTransform
        from .layers import NOM_COUCHE_SOURCE

        couches = QgsProject.instance().mapLayersByName(NOM_COUCHE_SOURCE)
        if not couches:
            QMessageBox.warning(self, "Carte", "Afficher d'abord la couche des magasins.")
            return
        couche = couches[0]
        index = {f["id_source"]: f for f in couche.getFeatures()}
        crs_src = couche.crs()
        crs_wgs = QgsCoordinateReferenceSystem("EPSG:4326")
        transform = None
        if crs_src != crs_wgs:
            transform = QgsCoordinateTransform(crs_src, crs_wgs, QgsProject.instance())
        for magasin in self.magasins:
            feat = index.get(magasin.id_source)
            if feat is None or feat.geometry() is None:
                continue
            pt = feat.geometry().asPoint()
            if transform:
                pt = transform.transform(pt)
            if magasin.lon is None or abs(magasin.lon - pt.x()) > 1e-8 or abs((magasin.lat or 0) - pt.y()) > 1e-8:
                corriger_point(magasin, pt.x(), pt.y())
        self._rafraichir_carte()
        self.journal.setText("Géométries de la couche reprises comme points corrigés.")

    def _rapprocher(self):
        try:
            self._charger_referentiels()
        except Exception as exc:
            QMessageBox.warning(self, "Rapprochement", str(exc))
            return
        rapprocher_lot(self.magasins, self.codata, self.poles, self.seuils)
        noter_lot(self.magasins, self.seuils)
        self.table_match.setRowCount(0)
        for magasin in self.magasins:
            row = self.table_match.rowCount()
            self.table_match.insertRow(row)
            valeurs = [
                magasin.id_source,
                magasin.id_codata or "",
                magasin.id_pole or "",
                magasin.id_ss_pole or "",
                magasin.type_pole,
                magasin.origine_rapprochement,
                magasin.conflit,
            ]
            for col, val in enumerate(valeurs):
                self.table_match.setItem(row, col, QTableWidgetItem(val))
        self._rafraichir_relecture()
        self.journal.setText("Rapprochement terminé. Relire les scores avant écriture.")

    def _charger_referentiels(self):
        tables = self.config.get("tables") or {}
        if not tables.get("codata") or not tables.get("poles"):
            raise ValueError("Renseigner les tables Codata et pôles.")
        db = ConnexionPostgis(self.config)
        db.connecter()
        try:
            cols_c = self.config.get("colonnes_codata") or {}
            cols_p = self.config.get("colonnes_poles") or {}
            _, lignes_c = db.lire_points(tables["codata"], cols_c.get("geom", "geom"))
            _, lignes_p = db.lire_points(tables["poles"], cols_p.get("geom", "geom"))
        finally:
            db.fermer()
        self.codata = charger_codata(lignes_c, cols_c)
        self.poles = charger_poles(lignes_p, cols_p)

    def _rafraichir_relecture(self):
        filtre = self.filtre_relecture.currentText()
        self.table_relecture.setRowCount(0)
        for magasin in self.magasins:
            if filtre != "tous" and magasin.statut_relecture != filtre:
                continue
            row = self.table_relecture.rowCount()
            self.table_relecture.insertRow(row)
            valeurs = [
                magasin.id_source,
                magasin.nom_magasin,
                magasin.id_pole or "",
                magasin.id_ss_pole or "",
                "" if magasin.score is None else str(magasin.score),
                magasin.motif_score,
                magasin.statut_relecture,
                magasin.conflit,
            ]
            for col, val in enumerate(valeurs):
                item = QTableWidgetItem(val)
                item.setData(Qt.UserRole, magasin.id_source)
                self.table_relecture.setItem(row, col, item)

    def _magasin_selectionne(self):
        rows = self.table_relecture.selectionModel().selectedRows()
        if not rows:
            return None
        ident = self.table_relecture.item(rows[0].row(), 0).text()
        for magasin in self.magasins:
            if magasin.id_source == ident:
                return magasin
        return None

    def _statut_selection(self, statut):
        magasin = self._magasin_selectionne()
        if not magasin:
            QMessageBox.warning(self, "Relecture", "Sélectionner une ligne.")
            return
        magasin.statut_relecture = statut
        self._rafraichir_relecture()

    def _corriger_pole(self):
        magasin = self._magasin_selectionne()
        if not magasin:
            QMessageBox.warning(self, "Relecture", "Sélectionner une ligne.")
            return
        from qgis.PyQt.QtWidgets import QInputDialog

        id_pole, ok = QInputDialog.getText(self, "Correction", "id_pole", text=magasin.id_pole or "")
        if not ok:
            return
        id_ss, ok = QInputDialog.getText(
            self, "Correction", "id_ss_pole", text=magasin.id_ss_pole or ""
        )
        if not ok:
            return
        magasin.id_pole = id_pole.strip()
        magasin.id_ss_pole = id_ss.strip()
        magasin.statut_relecture = "corrige"
        noter_lot([magasin], self.seuils)
        magasin.statut_relecture = "corrige"
        self._rafraichir_relecture()

    def _creer_resultats(self):
        self._sauver_config_session()
        try:
            db = ConnexionPostgis(self.config)
            db.connecter()
            try:
                db.creer_table_resultats()
            finally:
                db.fermer()
        except Exception as exc:
            QMessageBox.warning(self, "Résultat", str(exc))
            return
        self.lbl_resultat.setText("Table de résultats prête.")

    def _ecrire_resultats(self):
        self._sauver_config_session()
        if not self.magasins:
            QMessageBox.warning(self, "Résultat", "Aucun magasin à écrire.")
            return
        incomplets = [m.id_source for m in self.magasins if not m.livrable_complet()]
        if incomplets:
            reponse = QMessageBox.question(
                self,
                "Résultat",
                f"{len(incomplets)} ligne(s) sans id_pole ou id_ss_pole. Écrire quand même avec leur statut ?",
            )
            if reponse != QMessageBox.Yes:
                return
        try:
            db = ConnexionPostgis(self.config)
            db.connecter()
            try:
                n = db.ecrire_resultats(self.magasins)
            finally:
                db.fermer()
        except Exception as exc:
            QMessageBox.warning(self, "Résultat", str(exc))
            return
        self.lbl_resultat.setText(f"{n} ligne(s) écrites dans la table de résultats uniquement.")
        self.journal.setText("Écriture terminée.")
