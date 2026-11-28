#!/bin/bash
# Cift tiklayarak arayuzu acar. Ilk calistirmada gerekli paketleri kurar.
# Python ortami iCloud ile eslenen Masaustu'nun DISINDA tutulur: iCloud .venv icindeki dosyalari
# "gizli" isaretliyor ve Qt gizli eklentileri yuklemiyor. Anaconda Python'u da kullanilmaz (qt.conf cakismasi).
cd "$(dirname "$0")"
V="$HOME/.venvs/pid_drone_fc"
if [ ! -x "$V/bin/python" ]; then
  /usr/bin/python3 -m venv "$V" && "$V/bin/pip" install -r requirements.txt
fi
exec "$V/bin/python" arayuz.py
