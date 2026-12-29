// SPDX-License-Identifier: GPL-2.0-only
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
uint32_t player[128], held, ready, last_stream, buttons;
uintptr_t control[38];
const char *active_title, *active_artist;
int moves, fail;
int read_pad(int handle, unsigned *b) {
  *b = buttons;
  return handle < 0 ? -1 : 0;
}
void next_song(void *p) {
  assert(p == player);
  moves++;
}
void back_song(void *p) {
  assert(p == player);
  moves--;
}
static int actual;
int wave(int a, char *p, int c, float fade, float volume) {
  assert(volume == 2 && fade == 1);
  int i = -1;
  assert(sscanf(p, "/APP_DATA/audio%d.wav", &i) == 1 && i >= 0);
  actual = i;
  return fail ? 0 : 42;
}
int stock(int a, char *p, int c, float volume, float fade) {
  assert(a == 9 && p && p[0] && c == 5 && volume == 2 && fade == 1);
  return 23;
}
int stock_fade(int a, char *p, int c, float x, float v, float f) {
  assert(x == 3);
  return stock(a, p, c, v, f);
}
extern int playtest(int, char *, int, int, float, float, float);
extern void query(void *, void *, void *);
static unsigned char group[192];
static unsigned order[6] = {2, 0, 3, 1, 4, 5};
static unsigned char songs[6][40];
extern char *step(void *, char *, int, int *);
static int count;
static int pos(void) {
  int i;
  memcpy(&i, group + 0x9c, 4);
  return i;
}
static void setpos(int i) { memcpy(group + 0x9c, &i, 4); }
static void put(void *p, void *value) { memcpy(p, &value, 8); }
static char *code(int i) { return (char *)&songs[order[i]][8]; }
char *select_song(void *p, char *name, int delta, int *flag) {
  assert(p == player && !flag);
  setpos((pos() + delta + count) % count);
  return code(pos());
}
int main(void) {
  put((char *)player + 0xb8, group);
  put(group + 0x30, songs);
  put(group + 0x38, songs + 6);
  put(group + 0xa8, order);
  for (int i = 0; i < 6; i++)
    sprintf(code(i), "stock%d", i);
  for (int s = 0; s < 8; s++)
    for (count = 1; count <= 6; count++) {
      put(group + 0xb0, order + count);
      player[48] = s;
      last_stream = 0;
      setpos(0);
      int custom[20], m = 0, order_expected[32], size = 0;
      for (int i = 0; i < 16; i++)
        if (s < 3 && (i & (1 << s)))
          custom[m++] = i;
      for (int i = 0; i < count; i++) {
        order_expected[size++] = i;
        for (int j = 0; j < m; j++)
          if (j * count / m == i)
            order_expected[size++] = -custom[j];
      }
      int cursor = 0;
      for (int i = 0; i < 500; i++) {
        int delta = i < 50 ? 1 : (i < 100 ? -1 : ((rand() % 2) ? 1 : -1));
        cursor = (cursor + delta + size) % size;
        char *name = step(player, "group", delta, 0);
        int result = i % 2 ? playtest(9, name, 5, 1, 3, 2, 1)
                           : playtest(9, name, 5, 0, 2, 1, 0);
        assert((result == 42 ? -actual : pos()) == order_expected[cursor]);
        uintptr_t row[27] = {0}, out[7] = {0};
        strcpy((char *)&row[7], "Stock");
        out[1] = (uintptr_t)name;
        strcpy((char *)player + 0x68, name);
        player[4] = result;
        query(out, row, player);
        if (result == 42) {
          char title[32];
          sprintf(title, "Song %d", actual);
          assert(!strcmp((char *)out[3], title));
          assert(!strcmp((char *)out[4], "Test artist"));
        } else
          assert(!strcmp((char *)out[3], "Stock"));
      }
      if (m) {
        last_stream = 0;
        setpos(0);
        fail = 1;
        char *name = step(player, "group", 1, 0);
        assert(playtest(9, name, 5, 0, 2, 1, 0) == 23 && !last_stream);
        fail = 0;
      }
    }
  puts("24,000 selections passed, including backward steps, tags and scene "
       "filtering");
}
