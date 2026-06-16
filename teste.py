import asyncio
from bleak import BleakClient

# O endereço MAC do seu BerryMed BM1000B
ENDERECO_MAC = "00:A0:50:C8:C7:4C"

# Função callback que é acionada toda vez que o sensor envia um pacote
def ao_receber_notificacao(sender: int, data: bytearray):
    # A notificação traz 20 bytes (4 pacotes de 5 bytes)
    # Vamos iterar de 5 em 5
    for i in range(0, len(data), 5):
        pacote = data[i:i+5]
        
        # Valida se o pacote tem 5 bytes e se o bit 7 do Byte 0 é 1 (0x80)
        if len(pacote) == 5 and (pacote[0] & 0x80):
            
            # Byte 4 é direto o valor de SpO2
            spo2 = pacote[4]
            
            # A frequência cardíaca pode passar de 127. 
            # O protocolo usa o bit 6 do Byte 0 como o bit mais significativo (MSB) do batimento.
            msb_hr = (pacote[0] & 0x40) << 1 
            hr = msb_hr | pacote[3]
            
            # Byte 1 é a curva de volume de sangue (pletismograma)
            curva = pacote[1]
            
            # Filtro básico: se SpO2 não é 0 e não é um valor inválido (acima de 100), o dedo está encaixado
            if 0 < spo2 <= 100:
                print(f"SpO2: {spo2}% | Batimentos: {hr} BPM | Curva: {curva}")
            else:
                print("Lendo sensor... (Aguardando estabilização ou dedo ausente)")


async def main():
    print(f"Tentando conectar ao dispositivo {ENDERECO_MAC}...")
    
    try:
        # Tenta estabelecer a conexão
        async with BleakClient(ENDERECO_MAC) as cliente:
            print(f"Conectado com sucesso: {cliente.is_connected}")
            
            # 1. Mapeamento de Serviços e Características
            print("\nMapeando características do dispositivo...")
            uuid_notificacao = None
            
            for servico in cliente.services:
                for char in servico.characteristics:
                    print(f" - UUID: {char.uuid} | Propriedades: {char.properties}")
                    # Encontra a primeira característica que suporta 'notify'
                    if "notify" in char.properties and uuid_notificacao is None:
                        uuid_notificacao = char.uuid
            
            # 2. Inscrição para receber os dados
            if uuid_notificacao:
                print(f"\nIniciando escuta na característica: {uuid_notificacao}")
                await cliente.start_notify(uuid_notificacao, ao_receber_notificacao)
                
                print("Lendo dados por 30 segundos... (Pressione Ctrl+C para parar)")
                await asyncio.sleep(30)
                
                await cliente.stop_notify(uuid_notificacao)
                print("Leitura finalizada.")
            else:
                print("\nNenhuma característica de notificação encontrada neste dispositivo.")
                
    except Exception as e:
        print(f"Erro durante a execução: {e}")

if __name__ == "__main__":
    asyncio.run(main())