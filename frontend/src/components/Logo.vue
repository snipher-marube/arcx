<script setup>
import logo from '../assets/logo-mark.png'
</script>

<template>
  <img class="logo" :src="logo" alt="ARCx" />
</template>

<style scoped>
.logo {
  display: block;
  block-size: 1.4em;
  inline-size: auto;
}

/* The mark is purple: on the dark theme it sits on a light plate so it stays readable. */
@media (prefers-color-scheme: dark) {
  .logo {
    padding: 0.08em 0.18em;
    border-radius: 0.15em;
    background: #fdfaf3;
  }
}
</style>
