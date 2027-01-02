<#
.SYNOPSIS
    Instala, inicia y detiene ESCOMPack en Windows (paquete de instalación local).

.DESCRIPTION
    Lo llaman los archivos .bat de la carpeta del paquete (doble clic). Cada
    comando revisa lo que necesita y explica qué hacer si falta algo.

    instalar     Revisa Docker, WSL y GNS3; construye las imágenes e inicia.
    actualizar   Tras reemplazar la carpeta por la de un .zip nuevo: detiene,
                 reconstruye con el código nuevo, inicia y borra las imágenes
                 viejas. Los datos se conservan.
    iniciar      Levanta los contenedores y abre http://localhost:8090.
    detener      Detiene los contenedores (los datos se conservan).
    inyector     Arranca el inyector del reenvío en WSL (dejar la ventana abierta).
    estado       Muestra qué está en marcha.
    exportar     Copia los archivos PCAP a la carpeta capturas-exportadas.
    desinstalar  Quita contenedores e imágenes; opcionalmente, también los datos.

    Compatible con Windows PowerShell 5.1.
#>

param(
    [Parameter(Position = 0)]
    [ValidateSet('instalar', 'actualizar', 'iniciar', 'detener', 'inyector', 'estado', 'exportar', 'desinstalar')]
    [string]$Comando = 'estado',

    # no abre el navegador ni el Explorador (pruebas o uso automatizado)
    [switch]$NoAbrir
)

# «Continue» y no «Stop»: en Windows PowerShell 5.1, con «Stop», lo que un
# programa externo (docker, wsl) escribe en stderr detiene el script antes de
# poder revisar $LASTEXITCODE y explicar el problema. Los cmdlets que deben
# detenerlo llevan -ErrorAction Stop.
$ErrorActionPreference = 'Continue'

# carpeta del paquete: la que contiene docker-compose.yml
$Raiz = Split-Path -Parent $PSScriptRoot
$Compose = Join-Path $Raiz 'docker-compose.yml'
$PuertoInyector = 8765
Set-Location $Raiz

# el puerto de la interfaz se lee de docker-compose.yml («127.0.0.1:<puerto>:80»),
# para que cambiarlo en ese archivo baste
$Coincidencia = [regex]::Match([IO.File]::ReadAllText($Compose), '127\.0\.0\.1:(\d+):80')
$Puerto = if ($Coincidencia.Success) { [int]$Coincidencia.Groups[1].Value } else { 8090 }
$Url = "http://localhost:$Puerto"
$UrlPrueba = "http://127.0.0.1:$Puerto/api/gns3/connection"

# proyecto de Docker Compose: «name:» del compose, salvo que COMPOSE_PROJECT_NAME
# lo cambie (así lo hacen las pruebas, para no tocar la instalación real)
$Proyecto = if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else {
    $Nombre = [regex]::Match([IO.File]::ReadAllText($Compose), '(?m)^name:\s*(\S+)')
    if ($Nombre.Success) { $Nombre.Groups[1].Value } else { 'escompack-local' }
}

# versión del paquete (la escribe make paquete en VERSION.txt)
$ArchivoVersion = Join-Path $Raiz 'VERSION.txt'
$Version = if (Test-Path $ArchivoVersion) { ([IO.File]::ReadAllText($ArchivoVersion)).Trim() } else { '' }

# --- Mensajes -------------------------------------------------------------

function Escribir-Titulo([string]$Texto) {
    Write-Host ''
    Write-Host "== $Texto ==" -ForegroundColor Cyan
}

function Escribir-Bien([string]$Texto) { Write-Host "  [OK] $Texto" -ForegroundColor Green }
function Escribir-Aviso([string]$Texto) { Write-Host "  [!]  $Texto" -ForegroundColor Yellow }
function Escribir-Error([string]$Texto) { Write-Host "  [X]  $Texto" -ForegroundColor Red }

function Salir-ConError([string]$Texto) {
    Escribir-Error $Texto
    exit 1
}

# --- Docker ---------------------------------------------------------------

function Invocar-Compose {
    # docker compose con el archivo del paquete; detiene el script si falla
    & docker compose -f $Compose @args
    if ($LASTEXITCODE -ne 0) {
        Salir-ConError "Falló «docker compose $($args -join ' ')»."
    }
}

function Revisar-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Salir-ConError ('No se encontró Docker. Instala Docker Desktop ' +
            '(https://www.docker.com/products/docker-desktop/) y vuelve a intentarlo.')
    }
    & docker info *> $null
    if ($LASTEXITCODE -ne 0) {
        Salir-ConError 'Docker Desktop no está abierto. Ábrelo, espera a que diga «Engine running» y vuelve a intentarlo.'
    }
    & docker compose version *> $null
    if ($LASTEXITCODE -ne 0) {
        Salir-ConError 'Falta Docker Compose v2 («docker compose»). Actualiza Docker Desktop.'
    }
    Escribir-Bien 'Docker Desktop está abierto.'
}

function Revisar-Puerto {
    # Docker Desktop no avisa si el puerto ya lo usa otro programa: el
    # contenedor arranca, pero la página nunca abre. Por eso se revisa antes.
    $enMarcha = & docker compose -f $Compose ps --status running -q frontend 2>$null
    if ($enMarcha) { return }
    $ocupado = Get-NetTCPConnection -State Listen -LocalPort $Puerto -ErrorAction SilentlyContinue
    if ($ocupado) {
        $proceso = (Get-Process -Id $ocupado[0].OwningProcess -ErrorAction SilentlyContinue).ProcessName
        Salir-ConError ("El puerto $Puerto está ocupado (por «$proceso»). Cambia «127.0.0.1:${Puerto}:80» " +
            'en docker-compose.yml por otro puerto libre, por ejemplo «127.0.0.1:8095:80», y vuelve a intentarlo.')
    }
    Escribir-Bien "El puerto $Puerto está libre."
}

function Esperar-Aplicacion {
    # la API responde a través de nginx cuando ya arrancaron los tres
    $limite = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $limite) {
        try {
            Invoke-WebRequest -Uri $UrlPrueba -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop | Out-Null
            return $true
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    return $false
}

# --- WSL y el inyector ----------------------------------------------------

function Ruta-WslConfig { Join-Path $env:USERPROFILE '.wslconfig' }

function Tiene-ModoMirrored {
    $ruta = Ruta-WslConfig
    if (-not (Test-Path $ruta)) { return $false }
    $texto = [IO.File]::ReadAllText($ruta)
    return [bool]($texto -match '(?im)^\s*networkingMode\s*=\s*mirrored\s*$')
}

function Activar-ModoMirrored {
    # agrega networkingMode=mirrored a [wsl2] y guarda una copia del original
    $ruta = Ruta-WslConfig
    $texto = ''
    if (Test-Path $ruta) {
        $texto = [IO.File]::ReadAllText($ruta)
        Copy-Item $ruta "$ruta.bak-escompack" -Force -ErrorAction Stop
    }
    if ($texto -match '(?im)^\s*networkingMode\s*=.*$') {
        $texto = [regex]::Replace($texto, '(?im)^\s*networkingMode\s*=.*$', 'networkingMode=mirrored')
    } elseif ($texto -match '(?im)^\s*\[wsl2\]\s*$') {
        $texto = [regex]::Replace($texto, '(?im)^(\s*\[wsl2\]\s*)$', "`$1`r`nnetworkingMode=mirrored", 1)
    } else {
        if ($texto.Length -gt 0 -and -not $texto.EndsWith("`n")) { $texto += "`r`n" }
        $texto += "[wsl2]`r`nnetworkingMode=mirrored`r`n"
    }
    # UTF-8 sin BOM: WSL no lee bien el archivo con BOM
    [IO.File]::WriteAllText($ruta, $texto)
}

function Revisar-Wsl([bool]$Obligatorio) {
    # $Obligatorio: el comando «inyector» no puede seguir sin WSL; «instalar» solo avisa
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
        $texto = 'No se encontró WSL. El reenvío lo necesita: ejecuta «wsl --install -d Ubuntu» como administrador.'
        if ($Obligatorio) { Salir-ConError $texto } else { Escribir-Aviso $texto; return $false }
    }
    & wsl.exe -e python3 --version *> $null
    if ($LASTEXITCODE -ne 0) {
        $texto = ('La distribución de WSL predeterminada no tiene python3. Instala Ubuntu ' +
            '(«wsl --install -d Ubuntu») y hazla la predeterminada («wsl --set-default Ubuntu»).')
        if ($Obligatorio) { Salir-ConError $texto } else { Escribir-Aviso $texto; return $false }
    }
    Escribir-Bien 'WSL tiene python3.'
    if (Tiene-ModoMirrored) {
        Escribir-Bien 'WSL usa la red en modo mirrored.'
        return $true
    }
    Escribir-Aviso ('WSL no usa la red en modo mirrored. El reenvío lo necesita para compartir ' +
        '127.0.0.1 con Windows y con GNS3.')
    $respuesta = Read-Host '  ¿Agrego «networkingMode=mirrored» a tu archivo .wslconfig? (s/n)'
    if ($respuesta -match '^[sS]') {
        Activar-ModoMirrored
        Escribir-Bien "Listo (copia del original: $(Ruta-WslConfig).bak-escompack)."
        Escribir-Aviso ('Para que tome efecto: cierra Docker Desktop, ejecuta «wsl --shutdown» ' +
            'en una terminal y vuelve a abrir Docker Desktop.')
    } else {
        Escribir-Aviso 'Sin el modo mirrored podrás capturar y editar, pero no reenviar.'
    }
    if ($Obligatorio) { exit 1 }
    return $false
}

# --- Comandos -------------------------------------------------------------

function Comando-Iniciar {
    Escribir-Titulo 'Iniciando ESCOMPack'
    Revisar-Docker
    Revisar-Puerto
    Invocar-Compose up -d
    Write-Host '  Esperando a que la aplicación responda...'
    if (-not (Esperar-Aplicacion)) {
        Salir-ConError 'La aplicación no respondió en 2 minutos. Revisa «Estado.bat» o los registros con «docker compose logs».'
    }
    Escribir-Bien "ESCOMPack está listo en $Url"
    Write-Host ''
    Write-Host '  La primera vez, en Inicio pulsa «Configurar» (junto al indicador de GNS3)'
    Write-Host '  y escribe la URL, el usuario y la contraseña de tu servidor de GNS3.'
    Write-Host '  Para reenviar paquetes, abre también «Inyector.bat».'
    if (-not $NoAbrir) { Start-Process $Url }
}

function Comando-Instalar {
    Escribir-Titulo 'Revisando los requisitos'
    Revisar-Docker
    Revisar-Wsl $false | Out-Null
    Escribir-Titulo 'Construyendo las imágenes (la primera vez tarda unos minutos)'
    Invocar-Compose build --pull
    Invocar-Compose pull mongodb
    Comando-Iniciar
}

function Comando-Actualizar {
    # la carpeta ya tiene el código nuevo; las imágenes todavía son las viejas
    $Titulo = if ($Version) { "Actualizando ESCOMPack a la versión $Version" } else { 'Actualizando ESCOMPack' }
    Escribir-Titulo $Titulo
    Revisar-Docker
    Write-Host '  Deteniendo la versión anterior (los datos se conservan)...'
    Invocar-Compose stop
    Escribir-Titulo 'Reconstruyendo las imágenes con el código nuevo'
    Invocar-Compose build --pull
    Invocar-Compose pull mongodb
    # «up» recrea los contenedores con las imágenes nuevas
    Comando-Iniciar
    # las imágenes anteriores quedan sin etiqueta; solo se borran las de este proyecto
    & docker image prune -f --filter "label=com.docker.compose.project=$Proyecto" *> $null
    Escribir-Bien 'Se borraron las imágenes de la versión anterior.'
}

function Comando-Detener {
    Escribir-Titulo 'Deteniendo ESCOMPack'
    Revisar-Docker
    Invocar-Compose stop
    Escribir-Bien 'Detenido. Las capturas y la configuración se conservan.'
}

function Comando-Inyector {
    Escribir-Titulo 'Inyector del reenvío'
    Revisar-Wsl $true | Out-Null
    Write-Host ''
    Write-Host "  Escuchando en 127.0.0.1:$PuertoInyector. Deja esta ventana abierta mientras reenvías;"
    Write-Host '  ciérrala (o pulsa Ctrl+C) al terminar.'
    Write-Host ''
    # wsl.exe traduce la carpeta actual de Windows (/mnt/c/...) y la ruta relativa funciona
    & wsl.exe -e python3 backend/scripts/injector.py --port $PuertoInyector
}

function Comando-Estado {
    Escribir-Titulo 'Estado de ESCOMPack'
    Revisar-Docker
    & docker compose -f $Compose ps
    try {
        Invoke-WebRequest -Uri $UrlPrueba -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop | Out-Null
        Escribir-Bien "La aplicación responde en $Url"
    } catch {
        Escribir-Aviso 'La aplicación no responde. Ábrela con «Iniciar.bat».'
    }
    # se pregunta a la aplicación, no al puerto: así se prueba el mismo
    # camino que usa el reenvío (contenedor → host.docker.internal → WSL)
    try {
        Invoke-WebRequest -Uri "http://127.0.0.1:$Puerto/api/forwarding/injector" -UseBasicParsing `
            -TimeoutSec 10 -ErrorAction Stop | Out-Null
        Escribir-Bien 'El inyector del reenvío está en marcha y la aplicación lo alcanza.'
    } catch {
        Escribir-Aviso 'El inyector no responde (solo hace falta para reenviar: «Inyector.bat»).'
    }
}

function Comando-Exportar {
    Escribir-Titulo 'Exportando las capturas'
    Revisar-Docker
    $destino = Join-Path $Raiz ('capturas-exportadas\' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
    New-Item -ItemType Directory -Path $destino -Force -ErrorAction Stop | Out-Null
    Invocar-Compose cp backend:/app/captures/. $destino
    $total = (Get-ChildItem $destino -Filter *.pcap).Count
    Escribir-Bien "$total archivos PCAP copiados a $destino"
    if (-not $NoAbrir) { Start-Process $destino }
}

function Comando-Desinstalar {
    Escribir-Titulo 'Desinstalando ESCOMPack'
    Revisar-Docker
    Write-Host '  Se quitarán los contenedores y las imágenes de ESCOMPack.'
    Write-Host '  Las capturas, la base de datos y la configuración se conservan, salvo que'
    Write-Host '  escribas BORRAR (antes puedes copiarlas con «Exportar.bat»).'
    $respuesta = Read-Host '  Escribe BORRAR para quitar también los datos, o Enter para conservarlos'
    if ($respuesta -ceq 'BORRAR') {
        Invocar-Compose down --rmi local --volumes
        Escribir-Bien 'ESCOMPack y sus datos se quitaron.'
    } else {
        Invocar-Compose down --rmi local
        Escribir-Bien 'ESCOMPack se quitó; los datos se conservan para una próxima instalación.'
    }
}

switch ($Comando) {
    'instalar' { Comando-Instalar }
    'actualizar' { Comando-Actualizar }
    'iniciar' { Comando-Iniciar }
    'detener' { Comando-Detener }
    'inyector' { Comando-Inyector }
    'estado' { Comando-Estado }
    'exportar' { Comando-Exportar }
    'desinstalar' { Comando-Desinstalar }
}
