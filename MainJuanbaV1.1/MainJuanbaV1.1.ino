#include <Arduino.h>
#include "MPU6050Handler.h"
#include "WiFiManager.h"
#include "UDPHandler.h"
#include "ButtonHandler.h"
#include "VibrationController.h"
#include "Modes.h"
#include "LinearModel.h"
#include "Metrics.h"


#include "DetectorDeCaida.h"
#include "get_features.h"
#include <Ticker.h>

const int VIBRATION_PIN = D6;
const int BUTTON_PIN = D5;
const bool MPU_CONNECTED = true;
const char MODES_QTY = 4;



Modes modes;
ButtonHandler buttonHandler(BUTTON_PIN);
MPU6050Handler mpuHandler;
WiFiManager wifiManager;
UDPHandler udpHandler;
VibrationController motorHandler;

bool isConnected = false;
String fallRisk = "0";

int currentMode = 2;  //This is the mode we are interested, this could change if the patient request it
//float acc_offset = 0;

#define INPUT_LENGTH 200
#define PREDICTION_LENGTH 50

// This is for the local prediction
float input_data[INPUT_LENGTH] = {0};
float scaled_input[INPUT_LENGTH];
float scaled_output[PREDICTION_LENGTH];
float prediction[PREDICTION_LENGTH];
int data_count = 0;

LinearModel model(INPUT_LENGTH, PREDICTION_LENGTH);

//Para los interrupts
volatile bool flagLeer = false; 
Ticker miTicker; 

void onTimer() {
  flagLeer = true;
}


//Para 

void setup() {
  Serial.begin(9600);

  if (MPU_CONNECTED) {
    Serial.println("|>>> Initializing MPU6050...");
    mpuHandler.begin();
    
    Serial.println("|>>> MPU6050 initialized.");
  }

  Serial.println("|>>> Initializing WiFi...");
  isConnected = wifiManager.begin();
  if (isConnected) {
    Serial.println("|>>> WiFi connected.");
    udpHandler.begin();
    Serial.println("|>>> UDP handler initialized.");
  } else {
    Serial.println("|>>> WiFi not connected. Check connection.");
  }

  //calibrateOffset();

  Serial.println("|>>> Initializing motor...");
  motorHandler.begin(VIBRATION_PIN);
  Serial.println("|>>> Motor initialized.");

  miTicker.attach(0.25, onTimer);

}


unsigned long lastSendTime = 0;

int messageIndex = 0;
int count = 0;
bool boolsecayo = false;
int secayo=0;

float ax = mpuHandler.getGyroX(); // en m/s²
float ay = mpuHandler.getGyroY();
float az = mpuHandler.getGyroZ();

float pitch = mpuHandler.getPitch(); // en grados
float roll  = mpuHandler.getRoll();
float yaw = mpuHandler.getYaw();

float accx = mpuHandler.getAccX();
float accy = mpuHandler.getAccY();
float accz = mpuHandler.getAccZ();

// Para las features.

float velocidad;

void loop()
{
  if (buttonHandler.read()) {
    currentMode++;
    if (currentMode > MODES_QTY) {
      currentMode = 1;
    }
    Serial.println("Mode changed to: " + String(currentMode));
    delay(50);
  }
    mpuHandler.update();

  if (currentMode == 3) {
    // Mode 3: Sending data via UDP and vibration control
    if (flagLeer) {
      flagLeer = false;
      ax = mpuHandler.getGyroX(); // en m/s²
      ay = mpuHandler.getGyroY();
      az = mpuHandler.getGyroZ();

      accz = mpuHandler.getAccZ();
      accx = mpuHandler.getAccX();
      accy = mpuHandler.getAccY();

      pitch = mpuHandler.getPitch(); // en grados
      roll  = mpuHandler.getRoll();
      yaw = mpuHandler.getYaw();

    
      velocidad = get_velocity(accx,accy,accz);

      // boolsecayo= detectFall(ax, ay, az, pitch, roll);
      if (boolsecayo == true ){
        secayo = 1;
      }
      //Serial.println(secayo);
      if(secayo == 1 ) {
        //motorHandler.control(100);
      }
      

      //String msg = modes.getMessage(pitch, roll, yaw, ax, ay, az, messageIndex);
      String msg = modes.getMessageAndFall(pitch, roll, yaw, ax, ay, az, accz, accx, accy, secayo, messageIndex);
      // Serial.println("MODE 3");
      // Serial.println(msg);
      modes.handleData(isConnected, lastSendTime, msg, fallRisk, messageIndex, motorHandler, udpHandler);
      // Serial.println(count++);
    }  
  }

}


void loop3() {
  if (buttonHandler.read()) {
    currentMode++;
    if (currentMode > MODES_QTY) {
      currentMode = 1;
    }
    Serial.println("Mode changed to: " + String(currentMode));
    delay(50);
  }
    mpuHandler.update();

  if (currentMode == 1) {
    // Mode 1: Inclination Mode
    unsigned long timeChange = 0;
    unsigned long onTime = 0;
    unsigned long offTime = 0;
    boolean isOn = false, alarmPin = false;
    float pitch = mpuHandler.getPitch();
    modes.inclinationMode(pitch, timeChange, onTime, offTime, isOn, alarmPin, VIBRATION_PIN);
  } 
  else if (currentMode == 2) {
    // Mode 2: 10 Meter Walk Mode
    unsigned long vibTime = 0; 
    unsigned long refTime = 1000;
    unsigned long vibDuration = 500;
    boolean isRef = false, sideChanged = false, alarmPin2 = false;
    char currentSide, lastSide = 'l';
    float roll = mpuHandler.getRoll();
    modes.tenMeterWalkMode(roll, vibTime, refTime, vibDuration, isRef, currentSide, lastSide, sideChanged, alarmPin2, VIBRATION_PIN);
  } 
  else if (currentMode == 3) {
      // Mode 3: Sending data via UDP and vibration control
      float ax = mpuHandler.getGyroX(); // en m/s²
      float ay = mpuHandler.getGyroY();
      float az = mpuHandler.getGyroZ();

      float pitch = mpuHandler.getPitch(); // en grados
      float roll  = mpuHandler.getRoll();
      float yaw = mpuHandler.getYaw();
    

    String msg = modes.getMessage(pitch, roll, yaw, 
                                  ax, ay, az, messageIndex);
    // Serial.println("MODE 3");
    // Serial.println(msg);
    modes.handleData(isConnected, lastSendTime, msg, fallRisk, messageIndex, motorHandler, udpHandler);
    // Serial.println(count++);
  }
  else if (currentMode == 4) {
    // Modo 4: Predicción offline con análisis de caída
    float new_data = mpuHandler.getRoll();  // Obtener el dato del sensor

    // Llenado del buffer de entrada (ventana deslizante)
    if (data_count < INPUT_LENGTH) {
        input_data[data_count] = new_data;
        data_count++;
    } else {
        for (int i = 1; i < INPUT_LENGTH; i++) {
            input_data[i - 1] = input_data[i];
        }
        input_data[INPUT_LENGTH - 1] = new_data;
    }

    // Predicción
    if (data_count == INPUT_LENGTH) {
        model.scaleData(input_data, mean_X, scale_X, INPUT_LENGTH, scaled_input);
        model.predict(scaled_input, scaled_output);
        model.unscaleData(scaled_output, mean_y, scale_y, PREDICTION_LENGTH, prediction);

        Serial.println("Prediction:");
        for (int i = 0; i < PREDICTION_LENGTH; i++) {
            Serial.print(prediction[i]);
            Serial.print(", ");
        }
        Serial.println();

        // =======================
        // Cálculo de métricas
        // =======================

        float rmse = computeRMSE(&input_data[INPUT_LENGTH - PREDICTION_LENGTH], prediction, PREDICTION_LENGTH);
        float slope = computeSlope(&input_data[INPUT_LENGTH - PREDICTION_LENGTH], PREDICTION_LENGTH);
        float curvature = computeCurvature(&input_data[INPUT_LENGTH - PREDICTION_LENGTH], PREDICTION_LENGTH);

        float fall_score = determineFall(rmse, slope, curvature);
        
        Serial.print("RMSE: "); Serial.println(rmse);
        Serial.print("Slope: "); Serial.println(slope);
        Serial.print("Curvature: "); Serial.println(curvature);
        Serial.print("Fall Risk Score: "); Serial.println(fall_score);
    }
}


}
