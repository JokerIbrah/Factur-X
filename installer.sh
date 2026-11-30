#!/bin/bash
echo "Installation des dépendances..."
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
echo
echo "Installation terminée. Pour lancer : .venv/bin/python main.py"