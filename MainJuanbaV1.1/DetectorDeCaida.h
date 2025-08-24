// DetectorDeCaida.h
#ifndef DETECTOR_DE_CAIDA_H
#define DETECTOR_DE_CAIDA_H

#include <Arduino.h>
#include <math.h>

bool detectFall(float ax, float ay, float az, float pitch, float roll);

#endif