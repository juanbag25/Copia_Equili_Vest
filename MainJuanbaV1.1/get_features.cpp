#include "get_features.h"

unsigned long tPrev;
float dt;
float velX=0, velY=0, velZ=0;
float velocity;


float get_velocity (float accx,float accy,float accz){
    // Pasar a unidades (m/s^2)
  // Calcular dt
  unsigned long tNow = micros();
  dt = (tNow - tPrev) / 1000000.0;
  tPrev = tNow;
    // Integrar (sin quitar gravedad todavía)
  if(abs(accx)> 0.1){
    velX += accx * dt;
  }
  velY += accy * dt;
  velZ += accz * dt;

  velocity= sqrt(pow(velX,2) + pow(velY,2) + pow(velZ,2));
  Serial.println("\n | acel en z= ");
  Serial.println(accz);
  return velocity;


}