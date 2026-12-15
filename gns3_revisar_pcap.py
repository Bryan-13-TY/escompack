from scapy.all import rdpcap

for numero, paquete in enumerate(rdpcap("backend/captures/Capture_icmp_20261207_013046_6810de5b.pcap"), start=1):
    print(numero, paquete.summary())
