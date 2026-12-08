<script setup>
// Draws a visual from the backend: { type, params }.
// Types and params are described in backend/services/hints.py (Visual).
// Things to count are friendly emoji (mangoes, goats, balls...). A child can tap
// each one to count it: it gets a number and the number is read aloud.
// For take-away (subtraction) pictures, the things taken away are crossed out.
// Money is Kenyan shillings, drawn simply: coins sized and coloured by value,
// and the KSh 50 note as a note.
import { computed, ref } from 'vue'
import { countOf, pickThing } from '../lib/counting.js'
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { t } from '../lib/i18n.js'
import { speak } from '../lib/speech.js'

const props = defineProps({
  visual: { type: Object, required: true },
  // Picks which emoji to show, so a problem and its hints show the same thing.
  seed: { type: String, default: '' },
})

const p = computed(() => props.visual.params)

const range = (n) => Array.from({ length: Math.max(0, n) }, (_, i) => i)

// --- Things to count -------------------------------------------------------------

const thing = computed(() => pickThing(props.seed))

// One group ("count"), two groups to put together ("first" + "second"), or a
// whole shared out into equal groups ("total" into "parts", for halves and quarters).
// Indexes run on across the groups, so counting all of them works.
const objectGroups = computed(() => {
  const v = p.value
  if ('count' in v) return [range(v.count)]
  if ('parts' in v) {
    const each = Math.floor(v.total / v.parts)
    return range(v.parts).map((g) => range(each).map((i) => g * each + i))
  }
  return [range(v.first), range(v.second).map((i) => v.first + i)]
})

// Take away: the last `take` things are crossed out. They can't be tapped;
// the child counts the ones that are left.
const taken = (i) => 'take' in p.value && i >= p.value.count - p.value.take

const counted = ref([]) // indexes in the order they were tapped

function countNumber(i) {
  const at = counted.value.indexOf(i)
  return at === -1 ? 0 : at + 1
}

function tap(i, event) {
  releaseFocusAfterPointer(event)
  if (counted.value.includes(i)) {
    counted.value = counted.value.filter((x) => x !== i) // tap again to un-count
  } else {
    counted.value = [...counted.value, i]
    speak(String(counted.value.length))
  }
}

// Ten-frames: cells filled with the first group, then the second group ("extra").
const frames = computed(() => {
  const size = p.value.size ?? 10
  const filled = p.value.filled ?? 0
  const extra = p.value.extra ?? 0
  const total = Math.max(size, filled + extra)
  const count = Math.ceil(total / 10)
  return range(count).map((f) =>
    range(10).map((c) => {
      const i = f * 10 + c
      if (i < filled) return i >= filled - (p.value.take ?? 0) ? 'taken' : 'first'
      if (i < filled + extra) return 'second'
      return i < size || f > 0 ? 'empty' : 'off'
    }),
  )
})

// Number line: labels from start to end, plus one empty box the child fills in.
// The blank box never shows its number.
const numberLine = computed(() => {
  const { start, end, blank } = p.value
  const from = Math.min(start, blank)
  const to = Math.max(end, blank)
  return range(to - from + 1).map((i) => {
    const n = from + i
    return { n, blank: n === blank }
  })
})

// Base-ten blocks: one number (tens, ones) or two (a_*, b_*).
const groups = computed(() => {
  const v = p.value
  if ('a_tens' in v) {
    return [
      { tens: v.a_tens, ones: v.a_ones },
      { tens: v.b_tens, ones: v.b_ones },
    ]
  }
  // Take away: cross out the tens taken, and the ones taken when there are enough.
  // When there aren't enough ones, the picture asks the child to break a ten first.
  const takeTens = v.take_tens ?? 0
  const takeOnes = (v.take_ones ?? 0) <= v.ones ? (v.take_ones ?? 0) : 0
  return [{ tens: v.tens, ones: v.ones, takeTens, takeOnes }]
})

// A stop on the jumps picture: an amount of money, or a time.
const stopText = (n) => t(p.value.oclock ? 'visual.oclock' : 'visual.shillings', { n })
const stopLabel = (n) => (p.value.oclock ? t('visual.oclock', { n }) : `KSh ${n}`)

// "1 shilling coin", "50 shilling note"
const moneyName = (value) => t(value >= 50 ? 'visual.note' : 'visual.coin', { value })

// Clock face: angles in degrees from 12 o'clock, going clockwise.
const clock = computed(() => {
  const { hour = 12, minute = 0 } = p.value
  const point = (deg, length) => {
    const rad = (deg * Math.PI) / 180
    return { x: 100 + length * Math.sin(rad), y: 100 - length * Math.cos(rad) }
  }
  return {
    numbers: range(12).map((i) => ({ n: i + 1, ...point((i + 1) * 30, 70) })),
    ticks: range(60).map((i) => ({ i, a: point(i * 6, 92), b: point(i * 6, i % 5 ? 88 : 84) })),
    hour: point(((hour % 12) + minute / 60) * 30, 38),
    minute: point(minute * 6, 56),
  }
})


const DAYS = range(7).map((i) => t(`visual.days.${i}`))

// Where the hands point, in words: what a sighted child reads from the face.
// It says where the hands are, not the time, so reading the clock is still the task.
function handsInWords({ hour, minute }) {
  const short =
    minute === 0
      ? t('visual.shortHandOn', { hour })
      : t('visual.shortHandBetween', { hour, next: (hour % 12) + 1 })
  return t('visual.longHand', { short, minute: minute / 5 || 12 })
}

const tensOnes = (tens, ones) =>
  t('visual.tensOnes', { tens: t('visual.tens', { count: tens }), ones: t('visual.ones', { count: ones }) })

// Flat shapes (circle, triangle, square, rectangle, pentagon, hexagon), drawn
// round the middle of a 200 by 200 box and turned in steps of
// 15 degrees. The rectangle is clearly longer than it is wide, so it can't be
// taken for a square.
const CORNERS = [
  [],
  [[0, -54], [62, 54], [-62, 54]], // centred top to bottom, so it sits in the middle
  [[-56, -56], [56, -56], [56, 56], [-56, 56]],
  [[-78, -40], [78, -40], [78, 40], [-78, 40]],
  [[0, -63], [67, -15], [41, 63], [-41, 63], [-67, -15]], // pentagon
  [[0, -70], [61, -35], [61, 35], [0, 70], [-61, 35], [-61, -35]], // hexagon
]

const shape = computed(() => {
  const angle = ((p.value.turn ?? 0) * 15 * Math.PI) / 180
  const turn = ([x, y]) => [
    Math.round(x * Math.cos(angle) - y * Math.sin(angle)),
    Math.round(x * Math.sin(angle) + y * Math.cos(angle)),
  ]
  const corners = (CORNERS[p.value.shape] ?? []).map(turn)
  return { corners, points: corners.map((c) => c.join(',')).join(' ') }
})

// A shape cut into 2 or 4 parts, equal or not, for halves and quarters. The cuts
// are a straight line down (and across, for 4 parts): through the middle for equal
// parts, off to one side for unequal ones.
const CUT_SIZES = { 0: [72, 72], 2: [56, 56], 3: [78, 40] } // half-width, half-height
const SHAPE_NAMES = { 0: 'circle', 2: 'square', 3: 'rectangle' } // keys of visual.shapes

const cutShape = computed(() => {
  const { shape, parts, equal } = p.value
  const [w, h] = CUT_SIZES[shape] ?? CUT_SIZES[2]
  const round = shape === 0
  const x = equal ? 0 : Math.round(w * 0.4)
  const y = parts === 4 ? (equal ? 0 : -Math.round(h * 0.45)) : null
  // How far a cut reaches: the edge of the box, or of the circle.
  const reach = (offset, half) => (round ? Math.round(Math.sqrt(w * w - offset * offset)) : half)
  const lines = [[x, -reach(x, h), x, reach(x, h)]]
  if (y !== null) lines.push([-reach(y, w), y, reach(y, w), y])
  // A number in the middle of each part, row by row; kept inside a circle's edge.
  const [lw, lh] = round ? [w * 0.75, h * 0.75] : [w, h]
  const xs = [(-lw + x) / 2, (x + lw) / 2]
  const ys = y === null ? [0] : [(-lh + y) / 2, (y + lh) / 2]
  const numbers = ys.flatMap((ly) => xs.map((lx) => [Math.round(lx), Math.round(ly)]))
  return { round, w, h, lines, numbers }
})

// Lines in a grid of 3 columns, straight or curved, each turned its own way so the
// two kinds aren't told apart by direction. Place i is curved when bit i is set.
const LINE_TURNS = [0, 60, 120, 30, 150, 90]
const lines = computed(() => {
  const { curved, total, mark } = p.value
  return range(total).map((i) => {
    const bent = Boolean(curved & (1 << i))
    const cx = 50 + (i % 3) * 100
    const cy = 50 + Math.floor(i / 3) * 100
    const d = bent ? 'M -34 10 Q 0 -40 34 10' : 'M -34 0 L 34 0'
    const marked = mark !== undefined && bent === Boolean(mark)
    return { d, transform: `translate(${cx} ${cy}) rotate(${LINE_TURNS[i]})`, marked }
  })
})

// A number pattern: the numbers in boxes, one box empty, with the jump between each.
const pattern = computed(() => {
  const { terms, blank, step, down } = p.value
  const boxes = [...terms.slice(0, blank), null, ...terms.slice(blank)]
  return { boxes, jump: `${down ? '−' : '+'}${step}` }
})

const label = computed(() => {
  const v = p.value
  switch (props.visual.type) {
    case 'objects':
      if ('take' in v) return t('visual.crossedOut', { things: countOf(v.count, thing.value), take: v.take })
      if ('parts' in v) return t('visual.shared', { things: countOf(v.total, thing.value), parts: v.parts })
      return 'count' in v
        ? countOf(v.count, thing.value)
        : t('visual.andMore', { first: countOf(v.first, thing.value), second: countOf(v.second, thing.value) })
    case 'ten-frame':
      if (v.take) return t('visual.tenFramesTaken', v)
      return t(v.extra ? 'visual.tenFrameExtra' : 'visual.tenFrame', v)
    case 'number-line':
      return t('visual.numberLine', { from: numberLine.value[0].n, to: numberLine.value.at(-1).n })
    case 'coins':
      return t('visual.money', { coins: v.coins.map(moneyName).join(', ') })
    case 'shape':
      // Never names the shape: that's the answer.
      if (!v.corners) return t('visual.shape')
      return t(shape.value.corners.length ? 'visual.shapeCorners' : 'visual.shapeRound')
    case 'lines':
      // Never says how many of each kind: counting them is the task.
      if (v.mark === undefined) return t('visual.lines', v)
      return t(v.mark ? 'visual.linesCurved' : 'visual.linesStraight', v)
    case 'pattern': {
      const boxes = pattern.value.boxes.map((n) => n ?? t('visual.emptyBox')).join(', ')
      return t(v.down ? 'visual.patternDown' : 'visual.pattern', { boxes, step: v.step })
    }
    case 'cut-shape': {
      // Says how many parts, never whether they are equal: that's the answer.
      const name = t(`visual.shapes.${SHAPE_NAMES[v.shape] ?? 'shape'}`)
      return t(v.numbers ? 'visual.cutShapeNumbered' : 'visual.cutShape', { shape: name, parts: v.parts })
    }
    case 'week':
      return t('visual.week', { day: t(`visual.days.${v.day}`) })
    case 'clock':
      return t('visual.clock', { hands: handsInWords(v) })
    case 'jumps': {
      const [first, ...rest] = v.stops.map(stopText)
      const stops = first + rest.map((stop) => t('visual.jumpTo', { stop })).join(t('visual.jumpThen'))
      return t('visual.jumps', { stops })
    }
    case 'base-ten':
      if ('take_tens' in v) {
        return t('visual.takeAway', { have: tensOnes(v.tens, v.ones), take: tensOnes(v.take_tens, v.take_ones) })
      }
      return groups.value.map((g) => tensOnes(g.tens, g.ones)).join(t('visual.plus'))
    default:
      return t('visual.picture')
  }
})
</script>

<template>
  <figure
    class="visual"
    :role="visual.type === 'objects' ? 'group' : 'img'"
    :aria-label="visual.type === 'objects' ? t('visual.tapToCount', { label }) : label"
  >
    <!-- Things to count: tap each one to count it -->
    <div v-if="visual.type === 'objects'" class="objects">
      <template v-for="(group, gi) in objectGroups" :key="gi">
        <span v-if="gi > 0 && !('parts' in p)" class="plus" aria-hidden="true">+</span>
        <span
          class="things"
          :class="'parts' in p ? 'share' : objectGroups.length > 1 && (gi === 0 ? 'first' : 'second')"
        >
          <template v-for="i in group" :key="i">
            <span v-if="taken(i)" class="thing taken" aria-hidden="true">
              <span class="emoji">{{ thing.emoji }}</span>
            </span>
            <button
              v-else
              type="button"
              class="thing"
              :class="{ counted: countNumber(i) }"
              :aria-pressed="countNumber(i) ? 'true' : 'false'"
              :aria-label="countNumber(i) ? t('visual.numbered', { thing: thing.one, n: countNumber(i) }) : thing.one"
              @click="tap(i, $event)"
            >
              <span class="emoji" aria-hidden="true">{{ thing.emoji }}</span>
              <span v-if="countNumber(i)" class="count-badge" aria-hidden="true">
                {{ countNumber(i) }}
              </span>
            </button>
          </template>
        </span>
      </template>
    </div>

    <!-- Ten-frames -->
    <div v-else-if="visual.type === 'ten-frame'" class="frames">
      <div v-for="(cells, f) in frames" :key="f" class="frame">
        <span v-for="(cell, c) in cells" :key="c" class="cell" :class="cell">
          <span v-if="cell !== 'empty' && cell !== 'off'" class="dot" :class="cell" />
        </span>
      </div>
    </div>

    <!-- Number line -->
    <ol v-else-if="visual.type === 'number-line'" class="number-line">
      <li v-for="item in numberLine" :key="item.n" :class="{ blank: item.blank }">
        <span v-if="!item.blank">{{ item.n }}</span>
        <span v-else class="question" aria-hidden="true">?</span>
      </li>
    </ol>

    <!-- Kenyan coins -->
    <ul v-else-if="visual.type === 'coins'" class="coins">
      <li
        v-for="(coin, i) in p.coins"
        :key="i"
        :class="[coin >= 50 ? 'note' : 'coin', `ksh-${coin}`]"
      >
        <span class="coin-unit">KSh</span>
        <span class="coin-value">{{ coin }}</span>
      </li>
    </ul>

    <!-- A flat shape to name, with a dot on each corner for the hint -->
    <svg v-else-if="visual.type === 'shape'" class="shape" viewBox="-100 -100 200 200">
      <circle v-if="p.shape === 0" r="72" />
      <polygon v-else :points="shape.points" />
      <template v-if="p.corners">
        <circle v-for="(c, i) in shape.corners" :key="i" class="corner" :cx="c[0]" :cy="c[1]" r="9" />
      </template>
    </svg>

    <!-- Straight and curved lines to count; the hint colours one kind -->
    <svg
      v-else-if="visual.type === 'lines'"
      class="lines"
      :viewBox="`0 0 300 ${p.total > 3 ? 200 : 100}`"
    >
      <path
        v-for="(l, i) in lines"
        :key="i"
        :d="l.d"
        :transform="l.transform"
        :class="{ marked: l.marked, faded: p.mark !== undefined && !l.marked }"
      />
    </svg>

    <!-- A number pattern with one box empty, and the jump between each box -->
    <ol v-else-if="visual.type === 'pattern'" class="pattern">
      <template v-for="(n, i) in pattern.boxes" :key="i">
        <li v-if="i > 0" class="jump" aria-hidden="true">{{ pattern.jump }}</li>
        <li class="box" :class="{ empty: n === null }">{{ n ?? '?' }}</li>
      </template>
    </ol>

    <!-- A shape cut into parts: halves, quarters, or not equal -->
    <svg v-else-if="visual.type === 'cut-shape'" class="shape cut" viewBox="-100 -100 200 200">
      <circle v-if="cutShape.round" :r="cutShape.w" />
      <rect
        v-else
        :x="-cutShape.w"
        :y="-cutShape.h"
        :width="cutShape.w * 2"
        :height="cutShape.h * 2"
        rx="2"
      />
      <line v-for="(l, i) in cutShape.lines" :key="i" :x1="l[0]" :y1="l[1]" :x2="l[2]" :y2="l[3]" />
      <template v-if="p.numbers">
        <text v-for="(n, i) in cutShape.numbers" :key="`n${i}`" :x="n[0]" :y="n[1]">{{ i + 1 }}</text>
      </template>
    </svg>

    <!-- The week in order: the day in the question marked, the answer left empty -->
    <ol v-else-if="visual.type === 'week'" class="week">
      <li
        v-for="(day, i) in DAYS"
        :key="day"
        :class="{ marked: i === p.day, blank: i === p.blank }"
      >
        <span v-if="i !== p.blank">{{ day.slice(0, 3) }}</span>
        <span v-else class="question" aria-hidden="true">?</span>
      </li>
    </ol>

    <!-- Clock face. The label never says the time: reading it is the child's job. -->
    <svg
      v-else-if="visual.type === 'clock'"
      class="clock"
      :class="{ 'highlight-hour': p.highlight_hour }"
      viewBox="0 0 200 200"
      aria-hidden="true"
    >
      <circle cx="100" cy="100" r="96" class="face" />
      <line
        v-for="t in clock.ticks"
        :key="t.i"
        :x1="t.a.x"
        :y1="t.a.y"
        :x2="t.b.x"
        :y2="t.b.y"
        class="tick"
      />
      <text
        v-for="num in clock.numbers"
        :key="num.n"
        :x="num.x"
        :y="num.y"
        class="number"
        text-anchor="middle"
        dominant-baseline="central"
      >
        {{ num.n }}
      </text>
      <line x1="100" y1="100" :x2="clock.minute.x" :y2="clock.minute.y" class="hand minute" />
      <line x1="100" y1="100" :x2="clock.hour.x" :y2="clock.hour.y" class="hand hour" />
      <circle cx="100" cy="100" r="5" class="pin" />
    </svg>

    <!-- Counting up: stops with an unknown jump between each pair -->
    <ol v-else-if="visual.type === 'jumps'" class="jumps">
      <template v-for="(stop, i) in p.stops" :key="stop">
        <li v-if="i > 0" class="jump" aria-hidden="true">
          <span class="question">+?</span>
          <span class="arrow">⟶</span>
        </li>
        <li class="stop">{{ stopLabel(stop) }}</li>
      </template>
    </ol>

    <!-- Base-ten blocks -->
    <div v-else-if="visual.type === 'base-ten'" class="base-ten">
      <template v-for="(g, gi) in groups" :key="gi">
        <span v-if="gi > 0" class="plus" aria-hidden="true">+</span>
        <span class="group">
          <span
            v-for="i in range(g.tens)"
            :key="`t${i}`"
            class="rod"
            :class="{ taken: i >= g.tens - (g.takeTens ?? 0) }"
          />
          <span class="cubes">
            <span
              v-for="i in range(g.ones)"
              :key="`o${i}`"
              class="cube"
              :class="{ taken: i >= g.ones - (g.takeOnes ?? 0) }"
            />
          </span>
        </span>
      </template>
    </div>
  </figure>
</template>

<style scoped>
.visual {
  margin: 0;
  padding: 1rem;
  border-radius: 16px;
  background: var(--surface);
  border: 2px solid var(--border);
  display: flex;
  justify-content: center;
  overflow-x: auto;
}

.objects,
.base-ten {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
  max-inline-size: 30rem;
}

.group {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 0.4rem;
  max-inline-size: 14rem;
}

.plus {
  font-size: 2rem;
  font-weight: 700;
  color: var(--muted);
}

.things {
  display: grid;
  grid-template-columns: repeat(5, auto); /* rows of five are easier to count */
  gap: 0.25rem;
  padding: 0.3rem;
  border-radius: 14px;
}

.things.first {
  border: 2px dashed var(--brand);
}

.things.second {
  border: 2px dashed var(--accent);
}

.things.share {
  border: 2px dashed var(--brand);
}

.thing {
  position: relative;
  display: grid;
  place-items: center;
  inline-size: 3rem;
  block-size: 3rem;
  padding: 0;
  border: none;
  border-radius: 12px;
  background: none;
  cursor: pointer;
}

.emoji {
  font-size: 2.2rem;
  line-height: 1;
}

/* Phones: five counters in a row must fit, or some scroll out of sight while counting.
   Tighter padding, and counters down to 44px: still a comfortable finger target. */
@media (max-width: 480px) {
  .visual {
    padding: 0.5rem;
  }

  .things {
    gap: 2px;
    padding: 2px;
  }

  .thing {
    /* shortcut: 130px is everything beside the counters (app, page and box padding, gaps)
       at phone sizes; recheck if those paddings change. Below 340px wide it still scrolls. */
    --fit: clamp(44px, calc((100vw - 130px) / 5), 3rem);
    min-inline-size: 0;
    min-block-size: 0;
    inline-size: var(--fit);
    block-size: var(--fit);
  }

  .emoji {
    font-size: calc(var(--fit) * 0.72);
  }
}

.thing.counted .emoji {
  opacity: 0.55;
}

.count-badge {
  position: absolute;
  inset-block-start: -0.2rem;
  inset-inline-end: -0.2rem;
  display: grid;
  place-items: center;
  min-inline-size: 1.4rem;
  block-size: 1.4rem;
  padding-inline: 0.2rem;
  border-radius: 999px;
  background: var(--brand);
  color: var(--brand-text);
  font-size: 0.85rem;
  font-weight: 800;
}

@media (prefers-reduced-motion: no-preference) {
  .thing.counted .emoji {
    animation: bounce 0.3s ease-out;
  }

  @keyframes bounce {
    50% {
      transform: scale(1.25);
    }
  }
}

/* Taken away: faded, with a cross over it. */
.taken {
  position: relative;
  opacity: 0.45;
}

.taken::after {
  content: '';
  position: absolute;
  inset: 0;
  background:
    linear-gradient(45deg, transparent 45%, var(--try) 45% 55%, transparent 55%),
    linear-gradient(-45deg, transparent 45%, var(--try) 45% 55%, transparent 55%);
}

.thing.taken {
  cursor: default;
}

/* A cross doesn't show on a thin ten-stick, so a taken stick is faded and outlined. */
.rod.taken {
  opacity: 0.3;
  outline: 2px dashed var(--try);
  outline-offset: 1px;
}

.rod.taken::after {
  content: none;
}

.dot.taken {
  background: var(--brand);
}

.dot {
  display: inline-block;
  inline-size: 1.6rem;
  block-size: 1.6rem;
  border-radius: 50%;
}

.dot.first {
  background: var(--brand);
}

.dot.second {
  background: var(--accent);
}

.frames {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  justify-content: center;
}

.frame {
  display: grid;
  grid-template-columns: repeat(5, 2.4rem);
  grid-auto-rows: 2.4rem;
  border: 3px solid var(--text);
  border-radius: 6px;
}

.cell {
  display: grid;
  place-items: center;
  border: 1px solid var(--border);
}

.cell.off {
  visibility: hidden;
}

.number-line {
  display: flex;
  list-style: none;
  margin: 0;
  padding: 0 0 0.6rem;
  border-block-end: 4px solid var(--text);
}

.number-line li {
  display: grid;
  place-items: center;
  min-inline-size: 3rem;
  font-size: 1.3rem;
  font-weight: 700;
}

.number-line li.blank {
  border: 3px dashed var(--brand);
  border-radius: 10px;
  min-block-size: 3rem;
}

.question {
  color: var(--brand);
}

.rod {
  display: inline-block;
  inline-size: 0.9rem;
  block-size: 9rem;
  background: repeating-linear-gradient(
    to bottom,
    var(--brand) 0 calc(0.9rem - 2px),
    var(--surface) calc(0.9rem - 2px) 0.9rem
  );
  border-radius: 3px;
}

.cubes {
  display: grid;
  grid-template-columns: repeat(2, 0.9rem);
  gap: 2px;
  align-content: end;
}

.cube {
  inline-size: 0.9rem;
  block-size: 0.9rem;
  background: var(--accent);
  border-radius: 2px;
}
.coins {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
  margin: 0;
  padding: 0;
  list-style: none;
  max-inline-size: 30rem;
}

/* Bigger value, bigger coin. KSh 10 and KSh 20 are two-coloured, like the real ones. */
.coin {
  --size: 3.4rem;
  --face: #c9ccd1; /* silver */
  --ring: #a4a8ae;
  display: grid;
  place-content: center;
  inline-size: var(--size);
  block-size: var(--size);
  border-radius: 50%;
  background: radial-gradient(circle, var(--face) 58%, var(--ring) 60%);
  border: 2px solid rgb(0 0 0 / 0.25);
  color: #222;
  line-height: 1;
  text-align: center;
}

.coin.ksh-5 {
  --size: 3.8rem;
  --face: #e2be5a; /* gold */
  --ring: #c9a23c;
}

.coin.ksh-10 {
  --size: 4.2rem;
  --face: #e2be5a;
  --ring: #b4b8be;
}

.coin.ksh-20 {
  --size: 4.6rem;
  --face: #c9ccd1;
  --ring: #d4ad45;
}

.note {
  display: grid;
  place-content: center;
  inline-size: 6.4rem;
  block-size: 3.4rem;
  border-radius: 6px;
  background: linear-gradient(90deg, #8fbf8a 0 30%, #b9dcb2 30%);
  border: 2px solid rgb(0 0 0 / 0.25);
  color: #1c3a1a;
  line-height: 1;
  text-align: center;
}

.shape {
  inline-size: min(100%, 12rem);
  margin-inline: auto;
}

.shape > circle:not(.corner),
.shape polygon {
  fill: var(--brand-soft);
  stroke: var(--brand);
  stroke-width: 5;
  stroke-linejoin: round;
}

.shape .corner {
  fill: var(--accent);
}

.lines {
  inline-size: min(100%, 18rem);
}

.lines path {
  fill: none;
  stroke: var(--text);
  stroke-width: 6;
  stroke-linecap: round;
}

.lines path.marked {
  stroke: var(--accent);
  stroke-width: 9;
}

.lines path.faded {
  opacity: 0.35;
}

.pattern {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.3rem;
}

.pattern .box {
  min-inline-size: 2.6rem;
  padding: 0.3rem 0.5rem;
  border: 2px solid var(--border);
  border-radius: 10px;
  font-size: 1.3rem;
  font-weight: 700;
  text-align: center;
}

.pattern .box.empty {
  border-style: dashed;
  border-color: var(--rule);
  color: var(--muted);
}

.pattern .jump {
  color: var(--accent);
  font-weight: 700;
}

.shape.cut rect {
  fill: var(--brand-soft);
  stroke: var(--brand);
  stroke-width: 5;
}

.shape.cut line {
  stroke: var(--text);
  stroke-width: 4;
  stroke-linecap: round;
}

.shape.cut text {
  fill: var(--text);
  font-size: 22px;
  font-weight: 700;
  text-anchor: middle;
  dominant-baseline: central;
}

.week {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.35rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.week li {
  display: grid;
  place-items: center;
  min-inline-size: 3.4rem;
  min-block-size: 3rem;
  border: 2px solid var(--border);
  border-radius: 10px;
  font-size: 1.1rem;
  font-weight: 700;
}

.week li.marked {
  border-color: var(--text);
  background: var(--brand);
  color: var(--brand-text);
}

.week li.blank {
  border: 3px dashed var(--brand);
}

.clock {
  inline-size: 14rem;
  block-size: 14rem;
}

.clock .face {
  fill: var(--surface);
  stroke: var(--text);
  stroke-width: 4;
}

.clock .tick {
  stroke: var(--muted);
  stroke-width: 1.5;
}

.clock .number {
  fill: var(--text);
  font-size: 17px;
  font-weight: 700;
}

.clock .hand {
  stroke: var(--text);
  stroke-linecap: round;
}

.clock .hand.hour {
  stroke-width: 8;
}

.clock .hand.minute {
  stroke-width: 4;
}

.clock .pin {
  fill: var(--text);
}

.clock.highlight-hour .hand.hour {
  stroke: var(--brand);
}

.clock.highlight-hour .hand.minute {
  opacity: 0.3;
}

.jumps {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: center;
  gap: 0.4rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.stop {
  padding: 0.5rem 0.8rem;
  border: 3px solid var(--text);
  border-radius: 10px;
  font-size: 1.3rem;
  font-weight: 700;
}

.jump {
  display: grid;
  justify-items: center;
  font-weight: 800;
}

.jump .arrow {
  font-size: 2rem;
  line-height: 1;
  color: var(--muted);
}

.coin-value {
  font-size: 1.4rem;
  font-weight: 800;
}

.coin-unit {
  font-size: 0.65rem;
  font-weight: 700;
}
</style>
