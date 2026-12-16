# Guía de topologías para capturar cada protocolo

Esta guía explica cómo generar tráfico en GNS3 para cada protocolo que
soporta ESCOMPack: ICMP, ARP, TCP, UDP, PIM, IGMP, MSDP y DVMRP. Bastan dos
topologías:

| Topología | Enlace a capturar | Protocolos |
|---|---|---|
| [Dos VPCS](#topología-1-dos-vpcs) | PC1 e0 ↔ PC2 e0 | ICMP, ARP, TCP y UDP |
| [Dos routers c7200](#topología-2-dos-routers-c7200) | R1 f0/0 ↔ R2 f0/0 | PIM, IGMP, MSDP y DVMRP |

Todos los comandos se probaron con GNS3 2.2, VPCS y la imagen
`c7200-a3jk9s-mz.124-25g` (IOS 12.4).

## Cómo capturar

En todas las pruebas el orden es el mismo:

1. Enciende los nodos de la topología en GNS3.
2. En ESCOMPack, abre **Captura**, elige el proyecto y el enlace indicado,
   el protocolo y el número de paquetes (por ejemplo, 10).
3. Presiona **Empezar captura**.
4. Genera el tráfico con los comandos de esta guía. La captura termina sola
   al reunir los paquetes.
5. Consulta la captura guardada en **Manipulación**.

Si el tráfico no alcanza el número de paquetes, repite el comando o detén
la captura con **Detener captura**; lo capturado hasta ese momento también
se guarda.

## Topología 1: dos VPCS

```
PC1 (VPCS) e0 ──── e0 PC2 (VPCS)
```

### Armado

1. Crea un proyecto y agrega dos VPCS.
2. Conecta `e0` de PC1 con `e0` de PC2.
3. Enciende las dos VPCS y asígnales una IP desde su consola:

```
PC1> ip 192.168.1.1/24
PC2> ip 192.168.1.2/24
```

Con `show ip` puedes revisar la IP de cada una.

### Tráfico por protocolo

Captura el enlace **PC1 e0 ↔ PC2 e0** y ejecuta en PC1:

| Protocolo | Comando en PC1 | Qué se genera |
|---|---|---|
| ICMP | `ping 192.168.1.2` | Solicitudes y respuestas de eco |
| ARP | `ping 192.168.1.50 -c 5` | Como la IP no existe, PC1 repite la pregunta ARP "¿quién tiene 192.168.1.50?" |
| TCP | `ping 192.168.1.2 -P 6 -p 80` | Segmentos TCP al puerto 80 y las respuestas de PC2 |
| UDP | `ping 192.168.1.2 -P 17 -p 5000` | Datagramas UDP al puerto 5000 |

En UDP, PC2 también puede contestar con ICMP. Solo se cuentan los paquetes
UDP, así que quizá tengas que repetir el comando.

## Topología 2: dos routers c7200

```
R1 (c7200) f0/0 ──── f0/0 R2 (c7200)
       10.0.12.1/24      10.0.12.2/24
```

### Armado

1. Crea un proyecto y agrega dos routers c7200.
2. Conecta `FastEthernet0/0` de R1 con `FastEthernet0/0` de R2. El c7200
   trae esa interfaz por defecto.
3. Enciende los routers. Si GNS3 lo pide, calcula el **Idle-PC**; sin él, el
   c7200 usa el 100 % del procesador.

### Configuración

Pega esta configuración en la consola de cada router.

**R1**

```
conf t
ip multicast-routing
interface FastEthernet0/0
 ip address 10.0.12.1 255.255.255.0
 ip pim sparse-dense-mode
 ip pim query-interval 1
 ip igmp query-interval 10
 ip igmp query-max-response-time 5
 no shutdown
exit
ip msdp peer 10.0.12.2 connect-source FastEthernet0/0
end
```

**R2**

```
conf t
ip multicast-routing
interface FastEthernet0/0
 ip address 10.0.12.2 255.255.255.0
 ip pim sparse-dense-mode
 ip pim query-interval 1
 ip igmp query-interval 10
 ip igmp query-max-response-time 5
 ip igmp join-group 239.1.1.1
 no shutdown
exit
ip msdp peer 10.0.12.1 connect-source FastEthernet0/0
end
```

Qué hace cada parte:

- `ip multicast-routing` activa el enrutamiento multicast.
- `ip pim sparse-dense-mode` activa PIM en la interfaz;
  `ip pim query-interval 1` hace que los routers se manden un *hello* cada
  segundo.
- `ip igmp query-interval 10` hace que se pregunte por los grupos cada 10
  segundos, en lugar de cada 60. `query-max-response-time` debe ser menor
  que ese intervalo.
- `ip igmp join-group 239.1.1.1` une a R2 a un grupo, para que responda a
  esas preguntas.
- `ip msdp peer` hace a R1 y R2 pares MSDP, con una sesión TCP en el
  puerto 639.

### Comprobar antes de capturar

En R1:

```
R1# show ip pim neighbor
R1# show ip msdp peer
```

- `show ip pim neighbor` debe mostrar a 10.0.12.2.
- `show ip msdp peer` debe indicar que la sesión está **Up**. Puede tardar
  unos segundos después de configurar los routers.

### Tráfico por protocolo

Captura el enlace **R1 f0/0 ↔ R2 f0/0**:

| Protocolo | Qué hacer durante la captura |
|---|---|
| PIM | Nada: los *hello* llegan cada segundo. |
| IGMP | Nada: llegan una pregunta cada 10 segundos y la respuesta de R2. Tarda alrededor de un minuto en reunir 10 paquetes. |
| MSDP | Con la sesión **Up**, ejecuta en R1 `clear ip msdp peer 10.0.12.2`. La sesión se reinicia y los routers vuelven a intercambiar mensajes. Si no alcanza, espera a que vuelva a estar **Up** y repite. |
| DVMRP | Ejecuta en R1 `mrinfo 10.0.12.2` varias veces. Cada consulta genera una pregunta y una respuesta DVMRP. |

## Cómo identifica ESCOMPack cada protocolo

- **MSDP** viaja sobre TCP en el puerto 639. Si capturas TCP en el enlace de
  los routers, los paquetes MSDP también aparecen.
- **DVMRP** viaja dentro de IGMP, con el tipo de mensaje 0x13. Si capturas
  IGMP mientras ejecutas `mrinfo`, los paquetes DVMRP también aparecen.
- **PIM** es el protocolo IP 103 e **IGMP**, el protocolo IP 2.

## Problemas frecuentes

| Problema | Qué hacer |
|---|---|
| ESCOMPack dice "Inicia los nodos en GNS3" | Enciende los nodos indicados y presiona ↻ junto a la lista de enlaces. |
| `clear ip msdp peer` no genera tráfico | La sesión no estaba **Up**. Revísala con `show ip msdp peer` y espera antes de reiniciarla. |
| IOS rechaza `ip igmp query-interval` o `query-max-response-time` | Quita esas líneas. IGMP funciona igual, pero la pregunta sale cada 60 segundos. |
| Los routers usan el 100 % del procesador | Calcula el Idle-PC del c7200 en GNS3. |
