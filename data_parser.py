"""
data_parser.py — Parsing do protocolo BCI (BerryMed BM1000B).

Decodifica pacotes de 5 bytes recebidos via notificação BLE,
extraindo SpO2, BPM e curva pletismográfica.
"""

from datetime import datetime
from models import RawReading


class DataParser:
    """
    Parser estático para o protocolo BCI de 5 bytes.

    Formato do pacote:
        Byte 0: Header (bit 7 = sync, bit 6 = MSB do BPM)
        Byte 1: Curva pletismográfica
        Byte 2: Status / flags
        Byte 3: BPM (7 bits inferiores)
        Byte 4: SpO2 (0-100%)
    """

    @staticmethod
    def parse(data: bytearray) -> list[RawReading]:
        """
        Decodifica um buffer de bytes em leituras brutas.

        O dispositivo envia ~20 bytes por notificação (4 pacotes de 5 bytes).
        Itera de 5 em 5, valida o sync bit e descarta valores inválidos.

        Args:
            data: Bytes brutos da notificação BLE.

        Returns:
            Lista de RawReading válidos (SpO2 entre 1 e 100).
        """
        readings: list[RawReading] = []
        now = datetime.now()

        for i in range(0, len(data), 5):
            packet = data[i:i + 5]

            # Pacote incompleto
            if len(packet) < 5:
                continue

            # Valida sync bit (bit 7 do byte 0 deve ser 1)
            if not (packet[0] & 0x80):
                continue

            spo2 = packet[4]
            # BPM: bit 6 do byte 0 é o MSB, byte 3 contém os 7 bits inferiores
            msb_hr = (packet[0] & 0x40) << 1
            bpm = msb_hr | packet[3]
            pleth = packet[1]

            # Descarta leituras fisiologicamente inválidas
            if spo2 <= 0 or spo2 > 100:
                continue

            readings.append(RawReading(spo2=spo2, bpm=bpm, pleth=pleth, timestamp=now))

        return readings
