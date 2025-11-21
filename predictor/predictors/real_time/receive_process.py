import csv
import socket


def save_to_csv(filename, data):
    # expect message with 11 tab-separated fields according to getMessageAndFall:
    # pitch, roll, yaw, gyroX, gyroY, gyroZ, accz, accx, accy, secayo, messageIndex
    parts = data.strip().split("\t")
    if len(parts) < 11:
        # not enough fields, ignore or log
        print(f"receive_process.save_to_csv: expected 11 fields, got {len(parts)}: {data}")
        return

    (
        pitch,
        roll,
        yaw,
        gyrox,
        gyroy,
        gyroz,
        accz,
        accx,
        accy,
        secayo,
        messageIndex,
    ) = parts[:11]

    fieldnames = [
        "pitch",
        "roll",
        "yaw",
        "gyrox",
        "gyroy",
        "gyroz",
        "accz",
        "accx",
        "accy",
        "secayo",
        "messageIndex",
    ]

    with open(filename, "a", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        if csvfile.tell() == 0:
            writer.writeheader()

        writer.writerow(
            {
                "pitch": pitch,
                "roll": roll,
                "yaw": yaw,
                "gyrox": gyrox,
                "gyroy": gyroy,
                "gyroz": gyroz,
                "accz": accz,
                "accx": accx,
                "accy": accy,
                "secayo": secayo,
                "messageIndex": messageIndex,
            }
        )


def receive_udp(filename, waiting_data_event, port=12345):
    UDP_IP = "0.0.0.0"
    UDP_PORT = port

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((UDP_IP, UDP_PORT))

    while True:
        data, addr = sock.recvfrom(1024)
        message = data.decode()
        # print("Waiting for data via UDP...", flush=True)

        save_to_csv(filename, message)
        waiting_data_event.set()
