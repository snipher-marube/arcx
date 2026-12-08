<template>
  <!-- Same drawing as docs/assets/logo.svg, in the theme's colours: the A is an arch,
       its crossbar one counter. -->
  <svg class="logo" viewBox="0 60 412 166" role="img" aria-label="ARCx">
    <g fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
      <path
        d="M20 200v-80a40 40 0 0 1 80 0v80M140 200V80h25a35 35 0 0 1 0 70h-25M170 150l35 50M336.4 97.6A60 60 0 1 0 336.4 182.4"
        stroke-width="22"
      />
      <path d="M368 181l28 28M368 209l28-28" stroke-width="14" />
    </g>
    <circle cx="60" cy="152" r="14" class="dot" />
  </svg>
</template>

<style scoped>
.logo {
  display: block;
  block-size: 1em;
  inline-size: 2.48em; /* the drawing's 412:166 ratio */
}

.dot {
  fill: var(--accent);
}
</style>
