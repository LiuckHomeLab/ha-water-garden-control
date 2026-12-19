// Programma ULP (ESP32-S3, ULP RISC-V) per il contatore giardino a batteria.
//
// Campiona il contatto reed ogni wakeup_period (50 ms in YAML), applica un
// debounce a campioni stabili, conta le chiusure e sveglia la CPU principale
// ogni PULSES_PER_WAKE impulsi. Le variabili globali sono visibili nelle
// lambda ESPHome come ulp_<nome> e sopravvivono al deep sleep.
//
// BOZZA da compilare e provare sul banco con la scheda scelta: verificare
// pin RTC, API GPIO ULP e corrente di sleep reale prima di chiudere la
// scatola. L'ESP32 classico NON e' supportato dal componente esp32_ulp.

#include <stdint.h>
#include "ulp_riscv.h"
#include "ulp_riscv_gpio.h"
#include "ulp_riscv_utils.h"

// Pin RTC collegato al reed (altro filo a GND). DEVE essere un pin RTC/LP
// valido sulla scheda scelta: da confermare con la scheda in mano.
#define REED_PIN GPIO_NUM_4
// Impulsi tra un risveglio e l'altro: 1000 con 1 L/impulso = 1 m3.
// Se il contatore e' 1 impulso/10 L, usa 100 per lo stesso 1 m3.
#define PULSES_PER_WAKE 1000
// Campioni stabili richiesti (50 ms x 3 = 150 ms di debounce).
#define DEBOUNCE_SAMPLES 3

uint32_t total_pulses = 0;    // -> ulp_total_pulses
uint32_t pulses_to_send = 0;  // -> ulp_pulses_to_send
uint32_t stable_level = 1;    // 1 = reed aperto (pull-up), 0 = chiuso
uint32_t debounce_count = 0;
uint32_t initialized = 0;

int main(void) {
  if (!initialized) {
    ulp_riscv_gpio_init(REED_PIN);
    ulp_riscv_gpio_input_enable(REED_PIN);
    ulp_riscv_gpio_pullup(REED_PIN);
    ulp_riscv_gpio_pulldown_disable(REED_PIN);
    stable_level = ulp_riscv_gpio_get_level(REED_PIN);
    initialized = 1;
    return 0;
  }

  uint32_t level = ulp_riscv_gpio_get_level(REED_PIN);

  if (level != stable_level) {
    debounce_count++;
    if (debounce_count >= DEBOUNCE_SAMPLES) {
      stable_level = level;
      debounce_count = 0;
      if (stable_level == 0) {  // fronte di chiusura = 1 impulso
        total_pulses++;
        pulses_to_send++;
        if (pulses_to_send >= PULSES_PER_WAKE) {
          pulses_to_send = 0;
          ulp_riscv_wakeup_main_processor();
        }
      }
    }
  } else {
    debounce_count = 0;
  }

  return 0;
}
