-include gns3.mk

# Inyector del reenvío a GNS3: se ejecuta en WSL, fuera de Docker (ver
# backend/scripts/injector.py). Puerto: INJECTOR_PORT=8765 make inyector
INJECTOR_PORT ?= 8765

.PHONY: inyector paquete
inyector:
	python3 backend/scripts/injector.py --port $(INJECTOR_PORT)

# Paquete de instalación local para Windows: dist/ESCOMPack-<versión>.zip
# (ver deploy/build_package.py). Otra versión: VERSION=1.0.1 make paquete
VERSION ?= 1.0.0

paquete:
	python3 deploy/build_package.py --version $(VERSION)
