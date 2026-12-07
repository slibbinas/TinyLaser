// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    TF card compatibility for the Hanboost T1 / T1 Pro.

    ESP-IDF sdmmc_card_init() enables CRC checks in SPI mode (CMD59) and gives
    up when the card answers "illegal command" (ESP_ERR_NOT_SUPPORTED).  The
    stock Hanboost firmware reads cards without CRC, so a card that worked
    there failed here with "sdmmc_card_init failed code 0x106".  When CMD59 is
    refused, the card is used without CRC, as the stock firmware does.

    While a card is being identified, ESP-IDF log lines are copied to the
    FluidNC log, so a card that still fails shows which step refused it.

    Linked with -Wl,--wrap=sdmmc_card_init -Wl,--wrap=sdmmc_init_spi_crc (t1/t1.ini).
*/

#include "Logging.h"

#include <esp_log.h>
#include <sdmmc_cmd.h>

#include <cstdarg>
#include <cstdio>
#include <cstring>

extern "C" {
esp_err_t __real_sdmmc_card_init(const sdmmc_host_t* host, sdmmc_card_t* card);
esp_err_t __real_sdmmc_init_spi_crc(sdmmc_card_t* card);

static int idf_to_fluidnc_log(const char* format, va_list args) {
    char line[160];
    int  n = vsnprintf(line, sizeof(line), format, args);
    for (size_t len = strlen(line); len && (line[len - 1] == '\n' || line[len - 1] == '\r'); --len) {
        line[len - 1] = '\0';
    }
    if (line[0]) {
        log_warn("IDF: " << line);
    }
    return n;
}

esp_err_t __wrap_sdmmc_card_init(const sdmmc_host_t* host, sdmmc_card_t* card) {
    vprintf_like_t previous = esp_log_set_vprintf(idf_to_fluidnc_log);
    esp_err_t      err      = __real_sdmmc_card_init(host, card);
    esp_log_set_vprintf(previous);
    return err;
}

esp_err_t __wrap_sdmmc_init_spi_crc(sdmmc_card_t* card) {
    esp_err_t err = __real_sdmmc_init_spi_crc(card);
    if (err == ESP_ERR_NOT_SUPPORTED) {
        log_warn("SD: card refuses CRC (CMD59), using it without CRC");
        return ESP_OK;
    }
    return err;
}
}
