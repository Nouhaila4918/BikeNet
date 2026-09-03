#include <stdbool.h>
#include <stdio.h>

#include "driver/gpio.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define BIKENET_BUTTON_GPIO GPIO_NUM_9
#define BUTTON_DEBOUNCE_MS 60
#define BUTTON_LOCKOUT_MS 700

static const char *TAG = "BikeNET_USB";

typedef struct {
    const char *type;
    const char *message;
} bikenet_danger_t;

static const bikenet_danger_t DANGERS[] = {
    {"SCHLAGLOCH", "Schlagloch erkannt"},
    {"UEBERHOLEN", "Kritisches Ueberholen"},
    {"BREMSUNG", "Stark gebremst"},
    {"FEINSTAUB", "Luftqualitaet schlecht"},
    {"BAUSTELLE", "Baustelle oder Engstelle"},
};

static size_t danger_index = 0;

static void send_next_warning(void)
{
    const size_t danger_count = sizeof(DANGERS) / sizeof(DANGERS[0]);
    const bikenet_danger_t *danger = &DANGERS[danger_index];

    /*
 * Die Meldung wird seriell über USB-OTG an das Smartphone übertragen.
 * service.py erkennt das Präfix "BIKENET:" und ergänzt die aktuelle Position.
 */
    printf("BIKENET:%s|%s\n", danger->type, danger->message);
    fflush(stdout);

    ESP_LOGI(TAG, "Warnung über USB gesendet: %s", danger->type);
    danger_index = (danger_index + 1U) % danger_count;
}

static void button_task(void *argument)
{
    bool previous_pressed = false;

    while (true) {
        const bool pressed = gpio_get_level(BIKENET_BUTTON_GPIO) == 0;

        if (pressed && !previous_pressed) {
            vTaskDelay(pdMS_TO_TICKS(BUTTON_DEBOUNCE_MS));

            if (gpio_get_level(BIKENET_BUTTON_GPIO) == 0) {
                send_next_warning();
                vTaskDelay(pdMS_TO_TICKS(BUTTON_LOCKOUT_MS));
            }
        }

        previous_pressed = pressed;
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}

void app_main(void)
{
    const gpio_config_t button_config = {
        .pin_bit_mask = 1ULL << BIKENET_BUTTON_GPIO,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };

    ESP_ERROR_CHECK(gpio_config(&button_config));

    ESP_LOGI(TAG, "BikeNET USB-OTG gestartet. BOOT-Taste sendet Warnungen.");

    xTaskCreate(
        button_task,
        "bikenet_button_task",
        3072,
        NULL,
        5,
        NULL
    );
}
