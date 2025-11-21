// DetectorDeCaida.cpp
#include "DetectorDeCaida.h"

const float T_FALL = 1 * 9.81; // Pido que la aceleraci[on de la caída sea mayor a 1 G 
const float T_IMPACT = 3 * 9.81; // Pido que la desaceleración del golpe sea mayor a 3G
const float T_ANGLE = 45.0; // grados
const unsigned long T_MIN_FALL = 50; // ms

float prev_acc_mag = 0;
float prev_pitch = 0, prev_roll = 0;
unsigned long fall_start_time = 0;
bool in_free_fall = false;
bool free_fall_min_time = false;

//float acc_offset = 0;
const int N_OFFSET = 200;


bool detectFall(float ax, float ay, float az, float pitch, float roll) {
    float acc_mag = sqrt(ax * ax + ay * ay + az * az);
    unsigned long now = millis();
    //Serial.println("\n | acc_mag= ");
    //Serial.println(acc_mag);

    if (acc_mag > T_FALL) {
        if (!in_free_fall) {
            fall_start_time = now;
            in_free_fall = true;
            prev_acc_mag = acc_mag;
            prev_pitch = pitch; //En la primera vez que itere el código y se detecte que estoy cayendo se redefine prev pitch como pitch
            prev_roll = roll;
        } else if (now - fall_start_time >= T_MIN_FALL) {
            free_fall_min_time = true;
            // sigue en caída libre, sigue true
        }
    } else {
        in_free_fall = false;
    }

    if (free_fall_min_time && acc_mag > T_IMPACT) {
        float delta_pitch = fabs(pitch - prev_pitch);
        float delta_roll = fabs(roll - prev_roll);

        if (delta_pitch > T_ANGLE || delta_roll > T_ANGLE) {
            in_free_fall = false;
            return true;
        }
    }

    return false;
}
