# ====== PARA EL BACKEND DE LA APLICACIÓN ======

# ====== Punto de partida ======
# Utiliza como base la imagen de Linux (Debian Linux)
# con la versión 3.14.4
FROM python:3.14.4-slim

# ====== Ubicación de trabajo ======
# Crea la carpeta /app dentro del contenedor
# todas las siguientes instrucciones se ejecutan
# dentro de esta carpeta
WORKDIR /app

# ====== Usuario sin privilegios ======
# La API no necesita permisos de root: no abre sockets raw
# (el tráfico lo captura GNS3) ni necesita libpcap. Se crea
# el usuario "escompack" y las carpetas donde escribe:
# - /app/captures: los archivos PCAP
# - /var/lib/escompack: la clave de cifrado (volumen de Docker)
# Un volumen nuevo copia el dueño y los permisos de estas
# carpetas, así que el usuario puede escribir en ellos.
RUN useradd --system --uid 10001 --no-create-home escompack \
    && mkdir -p /app/captures /var/lib/escompack \
    && chown escompack /app/captures /var/lib/escompack \
    && chmod 700 /var/lib/escompack

# ====== Copia de manifiestos ======
# Copia el archivo de depencias con la lista
# de librerías de Python desde la computadora
# al contenedor
COPY requirements.txt .

# ====== Instalación ======
# Ejecuta la instalación de todos los las
# librerías necesarias evitando que pip guarde
# los archivos descargados .whl en caché
RUN pip install --no-cache-dir -r requirements.txt

# ====== Copia del código ======
# Copia la carpeta app donde se encuentra en punto de
# entrada de la API al directorio /app/app/ en el
# contenedor
COPY app/ ./app/

# ====== Documentación del puertos ======
# La API (backend) dentro del contenedor escuchará en el
# puerto 8000
EXPOSE 8000

# ====== Usuario de ejecución ======
USER escompack

# ====== Comando de inicio ======

CMD ["uvicorn", "app.main:escom_pack", "--host", "0.0.0.0", "--port", "8000"]
