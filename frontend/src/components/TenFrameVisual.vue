<!-- frontend/src/components/TenFrameVisual.vue -->
<script setup>
import { computed } from 'vue'

const props = defineProps({
  a: { type: [Number, String], required: true },
  b: { type: [Number, String], required: true }
})

// Force them to be numbers just in case the backend sends strings
const numA = computed(() => Number(props.a))
const numB = computed(() => Number(props.b))

// Create arrays to loop over in the template. 
// We only fill up to 10 dots per frame.
const frameA = computed(() => Array.from({ length: 10 }, (_, i) => i < numA.value))
const frameB = computed(() => Array.from({ length: 10 }, (_, i) => i < numB.value))
</script>

<template>
  <div class="ten-frame-container" aria-label="Visual representation of the addition problem">
    <!-- First Number -->
    <div class="frame-wrapper">
      <div class="frame">
        <div v-for="(filled, index) in frameA" :key="`a-${index}`" class="cell">
          <div v-if="filled" class="dot pop-in"></div>
        </div>
      </div>
      <!-- Show a badge if the number is bigger than 10 -->
      <span v-if="numA > 10" class="overflow-badge">+{{ numA - 10 }} more</span>
    </div>

    <div class="plus">+</div>

    <!-- Second Number -->
    <div class="frame-wrapper">
      <div class="frame">
        <div v-for="(filled, index) in frameB" :key="`b-${index}`" class="cell">
          <div v-if="filled" class="dot pop-in"></div>
        </div>
      </div>
      <span v-if="numB > 10" class="overflow-badge">+{{ numB - 10 }} more</span>
    </div>
  </div>
</template>

<style scoped>
.ten-frame-container {
  display: flex;
  align-items: flex-start; /* Changed from center to align the overflow badges nicely */
  justify-content: center;
  gap: 1rem;
  margin-block: 1.5rem;
}

.frame-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
}

.frame {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  grid-template-rows: repeat(2, 1fr);
  gap: 2px;
  background: #ccc; /* Hardcoded fallback color */
  border: 2px solid #ccc;
  border-radius: 8px;
  padding: 2px;
}

.cell {
  width: 30px;
  height: 30px;
  background: #fff; /* Hardcoded fallback color */
  display: flex;
  align-items: center;
  justify-content: center;
}

.dot {
  width: 20px;
  height: 20px;
  background: #ff5722; /* Hardcoded bright orange/red so it's always visible */
  border-radius: 50%;
}

.plus {
  font-size: 2rem;
  font-weight: bold;
  color: #333;
  margin-top: 10px; /* Aligns the + sign with the middle of the frames */
}

.overflow-badge {
  font-size: 0.85rem;
  font-weight: bold;
  color: #ff5722;
  background: #ffebee;
  padding: 0.2rem 0.6rem;
  border-radius: 999px;
  white-space: nowrap;
}

/* A nice, smooth animation so the dots pop in when the problem loads */
.pop-in {
  animation: pop 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards;
}

@keyframes pop {
  0% { transform: scale(0); }
  100% { transform: scale(1); }
}
</style>