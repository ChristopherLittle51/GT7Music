// SPDX-License-Identifier: GPL-2.0-only
// Native GT7 1.73 MusicPlayer. Retain the game's shuffled order and use its
// own cursor. Each stock slot owns a range of zero or more custom tracks.
#include <stddef.h>
#include <stdint.h>
#define SCENES 32
typedef struct {
  uint32_t start, count;
} List;
typedef struct {
  uint32_t file, title, artist;
} Track;
typedef struct {
  List lists[SCENES];
  uint32_t routes[SCENES];
  Track tracks[];
} Catalog;
extern const Catalog catalog;
extern uint32_t last_stream;
extern const char *active_title, *active_artist;
extern char *select_song(void *, char *, int, int *);
typedef struct {
  const char *pending;
  void *owner, *group;
  unsigned scene, position, next, current;
  unsigned cursor[SCENES];
  unsigned direct[SCENES];
  int direction;
} Control;
extern Control control;
_Static_assert(sizeof(Control) <= 304, "control state exceeds reserved space");

static inline uint32_t number(void *p, unsigned off) {
  uint32_t n;
  __builtin_memcpy(&n, (char *)p + off, sizeof n);
  return n;
}
static inline uintptr_t addr(void *p, unsigned off) {
  uintptr_t a;
  __builtin_memcpy(&a, (char *)p + off, sizeof a);
  return a;
}
static inline unsigned boundary(unsigned i, unsigned n, unsigned m) {
  return ((uint64_t)i * m + n - 1) / n;
}
static char *group_code(void *g, unsigned i) {
  uintptr_t order = addr(g, 0xa8), base = addr(g, 0x30), end = addr(g, 0x38);
  if (!base || end <= base || !order)
    return NULL;
  unsigned index = number((void *)order, 4 * i);
  if (index >= (end - base) / 40)
    return NULL;
  char *s = (char *)(base + 40UL * index);
  return addr(s, 32) < 16 ? s + 8 : (char *)addr(s, 8);
}
static inline int eligible(char *s) { return s && *s && *s != '/'; }

// FEAT-GT7-918: groups own a short or heap-backed name at +8. A direct
// request may have no group, so accept explicit song bindings as well.
static const char *group_name(void *g) {
  if (!g)
    return NULL;
  return addr(g, 32) < 16 ? (char *)g + 8 : (const char *)addr(g, 8);
}
static unsigned char fold(unsigned char c) {
  return c >= 'A' && c <= 'Z' ? c + 32 : c;
}
static unsigned route(void *p, const char *code) {
  const unsigned native = number(p, 0xc0);
  // Race and replay have their own volume buses. A prior menu group can
  // remain selected when a new request starts on another bus.
  if (native == 1 || native == 2 || native >= 4)
    return native <= 2 ? native : SCENES;
  const char *group = group_name((void *)addr(p, 0xb8));
  for (unsigned i = 0; i < SCENES; i++) {
    if (!catalog.routes[i])
      continue;
    const char *rule = (const char *)&catalog + catalog.routes[i];
    while (*rule) {
      const char *value = *rule++ == '#' ? code : group;
      const char *r = rule;
      if (value) {
        while (*r && fold(*r) == fold(*value)) {
          ++r;
          ++value;
        }
        if (!*r && !*value)
          return i;
      }
      while (*rule)
        ++rule;
      ++rule;
    }
  }
  return native == 3 ? 6 : native;
}

char *step(void *p, char *name, int delta, int *flags) {
  control.pending = NULL;
  control.direction = 0;
  unsigned scene = route(p, NULL);
  void *g = (void *)addr(p, 0xb8);
  if (scene < SCENES && catalog.lists[scene].count >> 31) {
    char *result = select_song(p, name, delta, flags);
    control.pending = result;
    control.owner = p;
    control.scene = scene;
    control.direction = delta;
    return result;
  }
  if (scene >= SCENES || !g || !catalog.lists[scene].count ||
      *((unsigned char *)g + 0x98) == 1 || (delta != 1 && delta != -1))
    return select_song(p, name, delta, flags);
  List list = catalog.lists[scene];
  uintptr_t begin = addr(g, 0xa8), end = addr(g, 0xb0);
  unsigned pos = number(g, 0x9c);
  if (!begin || end <= begin || (end - begin) % 4 ||
      (end - begin) / 4 > UINT32_MAX / 4 || pos >= (end - begin) / 4)
    return select_song(p, name, delta, flags);
  unsigned n = (end - begin) / 4;
  unsigned first = boundary(pos, n, list.count),
           limit = boundary(pos + 1, n, list.count);
  control.direction = delta;
  unsigned turn = 0;
  if (last_stream && control.owner == p && control.group == g &&
      control.scene == scene && control.position == pos &&
      control.current <= limit - first)
    turn = control.current;
  char *code;
  unsigned next;
  if ((delta > 0 && turn < limit - first) || (delta < 0 && turn)) {
    code = group_code(g, pos);
    if (!eligible(code))
      return select_song(p, name, delta, flags);
    next = turn + delta;
  } else {
    code = select_song(p, name, delta, flags);
    if (delta > 0 || !eligible(code) || addr(g, 0xa8) != begin ||
        addr(g, 0xb0) != end)
      return code;
    pos = number(g, 0x9c);
    if (pos >= n)
      return code;
    first = boundary(pos, n, list.count);
    next = boundary(pos + 1, n, list.count) - first;
  }
  if (next) {
    control.owner = p;
    control.group = g;
    control.scene = scene;
    control.position = pos;
    control.next = next;
    control.pending = code;
  }
  return code;
}

// A new group can start directly, without a next/previous selection.
const char *resolve_track(void *p, const char *code) {
  const char *pending = control.pending;
  control.pending = NULL;
  control.current = 0;
  last_stream = 0;
  int direction = control.direction;
  control.direction = 0;
  unsigned scene = route(p, code);
  if (scene >= SCENES)
    return NULL;
  List list = catalog.lists[scene];
  unsigned k;
  if (list.count >> 31) {
    unsigned count = list.count & 0x7fffffffU;
    if (!count)
      return NULL;
    unsigned prev = control.cursor[scene];
    int back = pending && pending == code && p == control.owner &&
               scene == control.scene && direction < 0;
    k = back ? (prev > 1 ? prev - 2 : count - 1) : prev % count;
    control.cursor[scene] = k + 1;
    goto chosen;
  }
  if (!list.count)
    return NULL;
  if (!direction && !pending && code && *code) {
    // Alternate direct requests per location, leaving playlist skips alone.
    unsigned turn = control.direct[scene];
    control.direct[scene] = (turn + 1) % (2 * list.count);
    if (turn & 1)
      return NULL;
    k = turn / 2;
    goto chosen;
  }
  if (!pending || code != pending || p != control.owner ||
      addr(p, 0xb8) != (uintptr_t)control.group || scene != control.scene ||
      number(control.group, 0x9c) != control.position)
    return NULL;

  unsigned n = (addr(control.group, 0xb0) - addr(control.group, 0xa8)) / 4;
  if (!n || control.position >= n)
    return NULL;
  k = boundary(control.position, n, list.count) + control.next - 1;
  if (k >= list.count)
    return NULL;
  control.current = control.next;
chosen:;
  const Track *t = &catalog.tracks[list.start + k];
  const char *base = (const char *)&catalog;
  active_title = base + t->title;
  active_artist = base + t->artist;
  return base + t->file;
}
