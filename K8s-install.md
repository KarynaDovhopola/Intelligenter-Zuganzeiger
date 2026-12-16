# Bereitstellung von Intelligenter-Zuganzeiger in Kubernetes (Minikube)

Anleitung zum lokalen Starten der Anwendung (`Django + Daphne ASGI`, `Celery`, `PostgreSQL`, `Redis`) in einem Minikube-Cluster unter Windows (WSL2 / Docker-Treiber).

## Voraussetzungen

- **Docker Desktop** (mit aktiviertem WSL2-Backend)
- **Minikube**
- **kubectl**

## Architektur im Cluster

- **`web`** — Django / Daphne (ASGI + WebSockets `/ws/stellwerk/`), Port `8000` (`NodePort`)
- **`celery`** — Hintergrund-Worker Celery (`izz`)
- **`db`** — PostgreSQL 16 mit persistentem Volume (`PersistentVolumeClaim`)
- **`redis`** — Redis 7.4 (Celery-Broker und Channel Layer für Django Channels)

---

## Schnellstart

### 1. Minikube starten

```powershell
minikube start --driver=docker
kubectl get nodes
```

### 2. Docker-Image bauen und in Minikube laden

```powershell
docker build -t izz-app:local .
minikube image load izz-app:local
```

### 3. Kubernetes-Manifeste anwenden

```powershell
kubectl apply -f k8s/
kubectl get pods -w
```

### 4.Datenbankmigrationen ausführen und Fixtures laden

```powershell
kubectl exec -it deploy/web -- python manage.py migrate
kubectl exec -it deploy/web -- python manage.py loaddata default_data
```

## 5. Anwendung im Browser öffnen

```powershell
minikube service web --url

oder

kubectl port-forward svc/web 8000:8000
```