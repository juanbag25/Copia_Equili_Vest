import argparse
import json
import os
import socket
import csv
from collections import deque
from datetime import datetime

import matplotlib.pyplot as plt
import tkinter as tk
import numpy as np
from scipy.stats import linregress
from sklearn.metrics import mean_squared_error

from predictors.LSTMPredictor import LSTMPredictor
from predictors.XGBoostPredictor import XGBoostPredictor
from sensor_data_handler import SensorDataHandler


def get_predictor(config): # Esta función se encarga de devolver el predictor que se encuentra en el archivo de configuración
    """Returns the specified predictor in the config file"""
    model_name = config["model"]
    if model_name == "CNN":
        # TODO
        pass
    elif model_name == "LSTM":
        predictor = LSTMPredictor(config)
        pass
    elif model_name == "XGBoost":
        predictor = XGBoostPredictor(config)
    else:
        raise ValueError(f"Unknown model type: {model_name}")

    return predictor


def compute_rmse(real, pred):
    return np.sqrt(mean_squared_error(real, pred))


def compute_curvature(x, y):
    dx = np.gradient(x)
    dy = np.gradient(y)
    ddx = np.gradient(dx)
    ddy = np.gradient(dy)
    curvature = np.abs(ddx * dy - dx * ddy) / (dx**2 + dy**2) ** 1.5
    return curvature.mean()


def calculate_metrics(true_series, predicted_series):
    metrics_true = {
        "rmse": compute_rmse(true_series, predicted_series),
        "curvature": compute_curvature(np.arange(len(true_series)), true_series),
        "slope": linregress(np.arange(len(true_series)), true_series)[
            0
        ],  # [0] because we only want the slope
    }

    metrics_predicted = {
        "curvature": compute_curvature(
            np.arange(len(predicted_series)), predicted_series
        ),
        "slope": linregress(np.arange(len(predicted_series)), predicted_series)[
            0
        ],  # [0] because we only want the slope
    }

    return metrics_true, metrics_predicted


def determine_fall(
    metrics_true,
    metrics_predicted,
    threshold_rmse=3.0,
    threshold_slope=0.0,
    threshold_curvature=0.0,
    weight_rmse=0.3,
    weight_slope=0.5,
    weight_curvature=0.2,
):
    slope_diff = abs(metrics_true["slope"] - metrics_predicted["slope"])
    curvature_diff = abs(metrics_true["curvature"] - metrics_predicted["curvature"])

    weighted_rmse = (
        (metrics_true["rmse"] / threshold_rmse) * weight_rmse
        if threshold_rmse != 0
        else metrics_true["rmse"] * weight_rmse
    )
    weighted_slope = (
        (slope_diff / threshold_slope) * weight_slope
        if threshold_slope != 0
        else slope_diff * weight_slope
    )
    weighted_curvature = (
        (curvature_diff / threshold_curvature) * weight_curvature
        if threshold_curvature != 0
        else curvature_diff * weight_curvature
    )

    total_score = weighted_rmse + weighted_slope + weighted_curvature
    return total_score if total_score <= 1 else 1


def main():
    parser = argparse.ArgumentParser(
        description="Server for real-time predictor for time series data."
    )
    # allow either an explicit --config_file or a positional fallback
    parser.add_argument(
        "--config_file",
        "-c",
        dest="config_file",
        type=str,
        required=False,
        help="Path to the JSON configuration file.",
    )
    parser.add_argument(
        "pos_config_file",
        nargs="?",
        help="Optional positional config file path (fallback if --config_file is not provided).",
    )

    args = parser.parse_args() ## Esta linea es para leer los argumentos que el usuario ingresa al ejecutar el código.
    # prefer the explicit flag, otherwise use the positional argument
    config_path = args.config_file if args.config_file is not None else args.pos_config_file
    if config_path is None:
        parser.error("the following arguments are required: --config_file (or provide a positional config file)")

    if not os.path.isfile(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")
##Hasta aca en el main todo lo que se hace es abrir el archivo de configuracion 
    with open(config_path, "r") as f:
        config = json.load(f)
    config = config["server"] ## Esta linea es para leer el archivo de configuracion y guardar la parte del servidor en la variable config
    print(f"Plotting column: {config.get('column')} (change in config.json 'server' -> 'column')")
#config es una variable que contiene un diccionario con la configuracion del servidor

    # predictor = get_predictor(config)
    data_handler = SensorDataHandler()
    data_buffer = deque(maxlen=config["sequence_length"])
    # prediction_buffer = deque(maxlen=config["prediction_length"])

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
#Un socket es una herramienta que permite que dos programas (pueden estar en la misma computadora o en diferentes computadoras) se comuniquen entre sí enviando y recibiendo datos a través de una red (como Internet o una red local).
## socket.socket(...)  Esto crea un nuevo socket usando la librería estándar de Python llamada socket.Un socket es como un "enchufe virtual" que tu programa puede usar para enviar o recibir información.
## Socket.AF_INET significa que el socket usará la dirección IP de Internet (IPv4).
## Socket.SOCK_DGRAM significa que el socket usará el protocolo UDP (Protocolo de Datagramas de Usuario), que es un método para enviar datos sin necesidad de establecer una conexión previa. Es como enviar una carta sin asegurarte de que la otra persona esté lista para recibirla.
    output_dir = "./images/server/"
    os.makedirs(output_dir, exist_ok=True)

    # Data for plotting
    fig, ax1 = plt.subplots(figsize=(10, 6))
    ax2 = ax1.twinx()
    ax1.set_xlabel("Índice")
    ax1.set_ylabel("Data", color="blue")
    ax1.tick_params(axis="y", labelcolor="blue")
    ax2.set_ylabel("Fall Score", color="red")
    ax2.tick_params(axis="y", labelcolor="red")
    ax2.set_ylim(0, 1)

    # Data containers for plotting
    x_data = []
    y_data = []
    # sliding window size (show only last N samples)
    window_size = 50
    # annotations stored in-memory for redrawing: list of dicts with keys index,value,time,label
    ann_list = []
    ann_dir = os.path.join(os.path.dirname(output_dir), "annotations")
    os.makedirs(ann_dir, exist_ok=True)
    ann_file = os.path.join(ann_dir, "annotations.csv")
    # state: whether fall labeling is active (after pressing mark, labels become 1)
    fall_active = False
    # state: whether to stop receiving data
    stop_receiving = False

    # Create a separate small Tkinter window with a button to mark the fall start
    root = tk.Tk()
    root.title("Controles - Anotaciones")
    # Make window small and always on top
    root.geometry("220x80")
    try:
        root.wm_attributes("-topmost", 1)
    except Exception:
        pass

    def on_mark_click():
        nonlocal fall_active
        if not x_data:
            print("No hay datos aún para marcar.")
            return
        idx = len(x_data) - 1
        val = y_data[-1]
        now = datetime.now().isoformat()
        ann_dir = os.path.join(os.path.dirname(output_dir), "annotations")
        os.makedirs(ann_dir, exist_ok=True)
        ann_file = os.path.join(ann_dir, "annotations.csv")
        write_header = not os.path.isfile(ann_file)
        try:
            with open(ann_file, "a", newline="") as f:
                writer = csv.writer(f)
                if write_header:
                    writer.writerow(["timestamp", "index", "value", "label"])
                # label is 1 when fall_active becomes True
                label = 1
                writer.writerow([now, idx, val, label])
            # set the global state so future annotations are labeled 1
            fall_active = True
            # store annotation in-memory for persistent redrawing
            ann_list.append({"index": idx, "value": val, "time": now, "label": label})
            # immediate visual update
            try:
                ax1.scatter([idx], [val], color="green", s=80, zorder=5)
                ax1.axvline(idx, color="green", linestyle="--", alpha=0.6)
                plt.draw()
            except Exception:
                pass
            print(f"Marcado: index={idx}, value={val}, time={now}")
        except Exception as e:
            print(f"Error escribiendo anotacion: {e}")

    mark_btn = tk.Button(root, text="Marcar caída", command=on_mark_click)
    mark_btn.pack(expand=True, fill="both", padx=8, pady=8)

    def on_stop_click():
        nonlocal stop_receiving
        # set stop flag and close underlying socket to interrupt receives
        try:
            stop_receiving = True
            data_handler.close_socket()
            print("Recepción detenida por el usuario.")
        except Exception as e:
            print(f"Error al intentar detener la recepción: {e}")

    stop_btn = tk.Button(root, text="Detener recepción", command=on_stop_click)
    stop_btn.pack(expand=True, fill="both", padx=8, pady=(0,8))

    # allow marking via keyboard 'm' on both the Tk window and the matplotlib figure
    try:
        root.bind('<m>', lambda e: on_mark_click())
        root.bind('<M>', lambda e: on_mark_click())
    except Exception:
        pass

    def _on_key(event):
        try:
            key = event.key
        except Exception:
            key = None
        if key in ("m", "M"):
            on_mark_click()

    try:
        fig.canvas.mpl_connect('key_press_event', _on_key)
    except Exception:
        pass

    window_open = True
    plt.show(block=False)  # Non-blocking mode for real-time updates
    # y_fall_score = []

    while True:
        # non-blocking receive so UI stays responsive
        if stop_receiving:
            print("Salida del bucle principal: recepción detenida.")
            break
        data = data_handler.receive_udp_nonblocking(12345)
        # data = data_handler.simulate_data_reception("./columns/simulated.csv")
        fall_score = 0
        if data is None:
            # no data this iteration, keep looping
            # process UI events below
            pass
        else:
            data_buffer.append(float(data[config["column"]]))
            # if len(data_buffer) >= config["sequence_length"]:
            #     prediction = predictor.predict(np.array(data_buffer)) ## Acá llamo a la función propia predict, que tiene cada predictor en su código. el predictor lo obtuve previamente con la función get_predictor
            #     prediction_buffer.append(prediction)
            # if len(prediction_buffer) >= config["prediction_length"]:
            #     true_series = list(data_buffer)[-config["prediction_length"] :]
            #     predicted_series = prediction_buffer[0]

            #     metrics_true, metrics_predicted = calculate_metrics(
            #         true_series, predicted_series
            #     )

            #     fall_score = determine_fall(metrics_true, metrics_predicted)
            #     sock.sendto(str(fall_score).encode(), (config["ip"], config["port"])) ##ESTA LÍNEA DE ACÁ ES AL QUE VOY A TENER QUE USAR PARA ENVIAR LA DATA AL ARDUINO DE SI TEINE QUE VIBRAR O NO

            x_data.append(len(x_data))
            y_data.append(float(data[config["column"]]))
            # if fall_active, auto-annotate this sample as label=1 and store it
            if fall_active:
                now_sample = datetime.now().isoformat()
                try:
                    write_header_sample = not os.path.isfile(ann_file)
                    with open(ann_file, "a", newline="") as f:
                        writer = csv.writer(f)
                        if write_header_sample:
                            writer.writerow(["timestamp", "index", "value", "label"])
                        writer.writerow([now_sample, x_data[-1], y_data[-1], 1])
                    ann_list.append({"index": x_data[-1], "value": y_data[-1], "time": now_sample, "label": 1})
                except Exception as e:
                    print(f"Error auto-anotando sample: {e}")
        #print(y_data)
        #print("\n")

        # y_fall_score.append(fall_score)
        # ax2.plot(x_data, y_fall_score, label="Fall Score", color="red")

        # y_fall_score.append(fall_score)
        # ax2.plot(x_data, y_fall_score, label="Fall Score", color="red

        # draw only the last window_size samples
        start = max(0, len(x_data) - window_size)
        tail_x = x_data[start:]
        tail_y = y_data[start:]

        # clear and redraw axes to avoid overplotting
        ax1.clear()
        ax2.clear()
        ax1.set_xlabel("Índice")
        ax1.set_ylabel("Data", color="blue")
        ax1.tick_params(axis="y", labelcolor="blue")
        ax2.set_ylabel("Fall Score", color="red")
        ax2.tick_params(axis="y", labelcolor="red")
        ax2.set_ylim(0, 1)

        if tail_x and tail_y:
            ax1.plot(tail_x, tail_y, label="Data", color="blue")
            ax1.set_xlim(max(0, tail_x[0] - 1), tail_x[0] + window_size)

        # redraw annotations that fall within the visible window
        for ann in ann_list:
            ai = ann.get("index")
            if ai is not None and ai >= start and ai <= start + window_size:
                try:
                    ax1.scatter([ai], [ann.get("value")], color="green", s=80, zorder=5)
                    ax1.axvline(ai, color="green", linestyle="--", alpha=0.6)
                except Exception:
                    pass

        plt.title("Data por iteración")
        plt.tight_layout()

        output_file = os.path.join(output_dir, "data.png")
        plt.savefig(output_file)
        plt.draw()
        plt.pause(0.01)
        # process Tk events so the separate controls window stays responsive
        if 'window_open' in locals() and window_open:
            try:
                root.update()
            except Exception:
                # window was likely closed; stop trying to update it
                window_open = False


if __name__ == "__main__":
    main()
