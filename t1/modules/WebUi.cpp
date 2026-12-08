// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    The TinyLaser web page, built into the firmware (t1/web/index.html, gzipped by
    t1/web_ui.py).  WebUIServer serves it at "/" instead of the LittleFS
    index.html; the ESP3D page from LittleFS stays at "/?esp3d".  Being part of
    firmware.bin, the page always matches the firmware and updates with it.
*/

#include "generated/web_ui_gz.h"

#include <ESPAsyncWebServer.h>

bool t1_send_ui(AsyncWebServerRequest* request) {
    AsyncWebServerResponse* response = request->beginResponse(200, "text/html", TL_UI_GZ, TL_UI_GZ_LEN);
    response->addHeader("Content-Encoding", "gzip");
    response->addHeader("Cache-Control", "no-cache");
    request->send(response);
    return true;
}
