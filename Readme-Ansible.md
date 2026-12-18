# Automatisierte Bereitstellung mit Ansible (Minikube)

Anleitung zur vollautomatischen Installation und Bereitstellung von **Intelligenter-Zuganzeiger** (`Django + Daphne ASGI`, `Celery`, `PostgreSQL`, `Redis`) in einem lokalen **Minikube-Cluster** unter **Ubuntu 22.04 LTS** mithilfe von **Ansible**.

---

## Voraussetzungen

- **Betriebssystem:** Ubuntu 22.04 LTS (z. B. als VM in Hyper-V mit mindestens **4 GB RAM** und **25–30 GB Festplattenspeicher**)
- **Benutzer:** Ein regulärer Benutzer (z. B. `devops`) mit `sudo`-Rechten
- **Installierte Basis-Tools:** `git`, `ansible`

### Vorbereitung der VM (einmalig)

```bash
sudo apt update && sudo apt install -y git ansible
git clone https://github.com
cd Intelligenter-Zuganzeiger
```

---

## Projektstruktur (Ansible)

```text
ansible/
├── inventory.ini          # Ziel-Host (localhost für lokale Ausführung)
└── playbook.yml           # Haupt-Playbook für Installation & Deployment
```

### `ansible/inventory.ini`

```ini
[k8s_servers]
localhost ansible_connection=local
```

---

## Was das Playbook automatisiert

Das Playbook (`ansible/playbook.yml`) übernimmt alle Schritte von der Systemeinrichtung bis zum Start der Anwendung:

1. **Systemabhängigkeiten & Docker:** Installation von `docker.io`, `curl`, `conntrack`, `snapd` und Hinzufügen des Benutzers zur Gruppe `docker`.
2. **Kubernetes-Tools:** Installation von `kubectl` (über `snap`) und `minikube` (über das offizielle `.deb`-Paket).
3. **Cluster-Start:** Initialisierung des Minikube-Clusters mit dem Docker-Treiber (`minikube start --driver=docker --memory=2200mb`).
4. **Django-Konfiguration:** Anpassung von `ALLOWED_HOSTS` in `izz/settings.py` für den Zugriff über die VM-IP.
5. **Image-Build & Import:** Bau des lokalen Docker-Images (`izz-app:local`) und Laden in den Minikube-Cluster (`minikube image load`).
6. **Kubernetes-Manifeste:** Anwendung aller Ressourcen aus dem Verzeichnis `k8s/` (`Deployment`, `Service`, `ConfigMap`, `Secret`, `PersistentVolumeClaim`).
7. **Datenbank & Statische Dateien:** Warten auf die Bereitschaft von `db` und `web`, danach automatische Ausführung von:
   - `python manage.py migrate --noinput`
   - `python manage.py loaddata default_data`
   - `python manage.py collectstatic --noinput`

---

## Ausführung

Wechsle in das Projektverzeichnis und starte das Ansible-Playbook (gib bei der Abfrage `BECOME password:` dein `sudo`-Passwort ein):

```bash
cd ~/Intelligenter-Zuganzeiger
ansible-playbook -i ansible/inventory.ini ansible/playbook.yml --ask-become-pass
```

---

## Anwendung im Browser öffnen

Da Minikube in einem isolierten internen Netzwerk läuft, wird der Dienst `web` per Port-Forwarding für den Host (z. B. Windows-Browser) freigegeben:

```bash
kubectl port-forward --address 0.0.0.0 svc/web 8000:8000
```

Anschließend ist die Anwendung unter der IP-Adresse der VM erreichbar:

```text
http://<VM-IP-ADRESSE>:8000
```
*(Die aktuelle IP-Adresse der VM lässt sich mit `ip -4 addr show eth0 | grep inet` ermitteln.)*

---

## Nützliche Befehle für die Verwaltung

### Status der Pods und Services prüfen
```bash
kubectl get pods,svc
```

### Anwendung nach Code-Änderungen neu ausrollen
```bash
ansible-playbook -i ansible/inventory.ini ansible/playbook.yml --ask-become-pass
kubectl rollout restart deployment/web deployment/celery
```

### Minikube stoppen oder komplett zurücksetzen
```bash
minikube stop      # Cluster pausieren
minikube delete    # Cluster vollständig löschen
```