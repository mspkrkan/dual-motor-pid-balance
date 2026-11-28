#include "esc.h"
#include "driver/mcpwm_prelude.h"

static mcpwm_cmpr_handle_t karsilastirici[2] = {nullptr, nullptr};
static bool hazir = false;

#define DENE(x) do { if ((x) != ESP_OK) return false; } while (0)

bool escBaslat(int pinSol, int pinSag, uint32_t hz, uint32_t baslangicUs) {
  mcpwm_timer_handle_t zamanlayici;
  mcpwm_timer_config_t zc = {};
  zc.group_id = 0;
  zc.clk_src = MCPWM_TIMER_CLK_SRC_DEFAULT;
  zc.resolution_hz = 1000000;                 // 1 tik = 1 us
  zc.period_ticks = 1000000 / hz;
  zc.count_mode = MCPWM_TIMER_COUNT_MODE_UP;
  DENE(mcpwm_new_timer(&zc, &zamanlayici));

  mcpwm_oper_handle_t op;
  mcpwm_operator_config_t oc = {};
  oc.group_id = 0;
  DENE(mcpwm_new_operator(&oc, &op));
  DENE(mcpwm_operator_connect_timer(op, zamanlayici));

  const int pinler[2] = {pinSol, pinSag};
  for (int i = 0; i < 2; i++) {
    mcpwm_comparator_config_t kc = {};
    kc.flags.update_cmp_on_tez = true;        // yeni deger periyot basinda gecerli olur
    DENE(mcpwm_new_comparator(op, &kc, &karsilastirici[i]));
    DENE(mcpwm_comparator_set_compare_value(karsilastirici[i], baslangicUs));

    mcpwm_gen_handle_t gen;
    mcpwm_generator_config_t gc = {};
    gc.gen_gpio_num = pinler[i];
    DENE(mcpwm_new_generator(op, &gc, &gen));
    DENE(mcpwm_generator_set_action_on_timer_event(gen,
        MCPWM_GEN_TIMER_EVENT_ACTION(MCPWM_TIMER_DIRECTION_UP, MCPWM_TIMER_EVENT_EMPTY, MCPWM_GEN_ACTION_HIGH)));
    DENE(mcpwm_generator_set_action_on_compare_event(gen,
        MCPWM_GEN_COMPARE_EVENT_ACTION(MCPWM_TIMER_DIRECTION_UP, karsilastirici[i], MCPWM_GEN_ACTION_LOW)));
  }
  DENE(mcpwm_timer_enable(zamanlayici));
  DENE(mcpwm_timer_start_stop(zamanlayici, MCPWM_TIMER_START_NO_STOP));
  hazir = true;
  return true;
}

void escYaz(uint32_t solUs, uint32_t sagUs) {
  if (!hazir) return;
  mcpwm_comparator_set_compare_value(karsilastirici[0], solUs);
  mcpwm_comparator_set_compare_value(karsilastirici[1], sagUs);
}
