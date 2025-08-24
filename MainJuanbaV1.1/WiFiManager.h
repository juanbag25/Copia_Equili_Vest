#ifndef WIFIMANAGER_H
#define WIFIMANAGER_H

#include <ESP8266WiFi.h>

class WiFiManager {
  public:
    bool begin();
  
  private:
    const char* ssid = "RouterBrainware";
    const char* password = "!Brainware@451";
};

#endif
