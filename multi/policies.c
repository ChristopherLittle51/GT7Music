// SPDX-License-Identifier: GPL-2.0-only
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
extern const char *resolve_track(void *, const char *);
extern char *step(void *, char *, int, int *);
unsigned last_stream;
uintptr_t control[38];
const char *active_title, *active_artist;
char *select_song(void *p, char *name, int delta, int *f) { return name; }
int main(void) {
  unsigned player[128] = {0};
  char *code = "native";
  for (int i = 0; i < 8; i++) {
    player[48] = i;
    const char *p = resolve_track(player, code);
    if (i >= 4)
      assert(!p);
    else
      assert(!strcmp(p, "/APP_DATA/audio0.wav"));
  }
  player[48] = 0;
  assert(!strcmp(resolve_track(player, code), "/APP_DATA/audio1.wav"));
  player[48] = 2;
  assert(!strcmp(resolve_track(player, code), "/APP_DATA/audio1.wav"));
  player[48] = 0;
  for (int i = 0; i < 50; i++) {
    int d = i % 4 < 2 ? 1 : -1;
    const char *p = resolve_track(player, step(player, code, d, 0));
    int expected = (int[]){2, 0, 2, 1}[i % 4];
    assert(p[15] == '0' + expected);
    assert(active_title[5] == '0' + expected);
  }
  // A disabled named group must not fall through to the menus-only policy.
  unsigned char group[192] = {0};
  void *ptr = group;
  memcpy((char *)player + 0xb8, &ptr, sizeof ptr);
  char *long_name = "pavilion_gtauto";
  memcpy(group + 8, &long_name, 8);
  group[32] = 31;
  assert(!resolve_track(player, code));
  long_name = "race_intro_ev_asia_sunday";
  memcpy(group + 8, &long_name, 8);
  assert(!strcmp(resolve_track(player, code), "/APP_DATA/audio0.wav"));
  assert(!resolve_track(player, code));
  long_name = "pavilion_home";
  memcpy(group + 8, &long_name, 8);
  assert(!strcmp(resolve_track(player, code), "/APP_DATA/audio0.wav"));
  long_name = "race_standby_ev_eu_gtcup";
  memcpy(group + 8, &long_name, 8);
  assert(!strcmp(resolve_track(player, code), "/APP_DATA/audio1.wav"));
  long_name = "pavilion_brandcentral";
  memcpy(group + 8, &long_name, 8);
  assert(!strcmp(resolve_track(player, code), "/APP_DATA/audio0.wav"));
  assert(!resolve_track(player, code));
  long_name = "pavilion_tuningshop";
  memcpy(group + 8, &long_name, 8);
  assert(!strcmp(resolve_track(player, code), "/APP_DATA/audio0.wav"));
  puts("Direct requests, disabled override and independent location cursors "
       "passed");
  puts(
      "Independent cursors, original scene isolation, wrap and reverse passed");
}
