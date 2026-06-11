# Dashboard expérimentation effacement carbone (maquette)

Maquette de dashboard pour suivre l'effet des créneaux gratuits de 4h
(périodes de réseau peu carboné) sur la consommation de 55 clients
(profils HP/HC, EV, Tarif fixe).

## Installation

```
pip install -r requirements.txt
```

## Génération des données (fictives)

```
python data_generator.py
```

Crée les fichiers CSV dans `data/` (clients, créneaux, consommation horaire,
métriques avant/pendant/après par client et créneau).

## Lancer le dashboard

```
streamlit run app.py
```

## Vues disponibles

- **Portefeuille** : vue agrégée sur l'ensemble des 55 clients
- **Par profil** : filtre sur HP/HC, EV, Tarif fixe
- **Client individuel** : courbe de consommation avec créneaux surlignés,
  détail avant/pendant/après par créneau
