<!--
teleported into the hovered grid's .ag-root-wrapper: AG Grid's theme defines its variables there, so the box takes
the colors of the theme's tooltip
-->
<template>
  <Teleport v-if="wrapper" :to="wrapper">
    <div v-show="key && $slots[key]" ref="box" class="cell-tooltip" :style="{ left: left + 'px', top: top + 'px' }">
      <slot v-if="key" :name="key"></slot>
    </div>
  </Teleport>
</template>

<script>
const GAP = 12;

export default {
  data() {
    return { wrapper: null, key: null, left: 0, top: 0 };
  },
  // the box follows the pointer over the whole page, so it is in place before the next cell shows it
  mounted() {
    this.follow = (event) => {
      const box = this.$refs.box;
      const width = box ? box.offsetWidth : 0;
      const height = box ? box.offsetHeight : 0;
      const fitsRight = event.clientX + GAP + width <= window.innerWidth;
      const fitsBelow = event.clientY + GAP + height <= window.innerHeight;
      this.left = fitsRight ? event.clientX + GAP : Math.max(0, event.clientX - GAP - width);
      this.top = fitsBelow ? event.clientY + GAP : Math.max(0, event.clientY - GAP - height);
    };
    document.addEventListener("mousemove", this.follow);
  },
  unmounted() {
    document.removeEventListener("mousemove", this.follow);
  },
  methods: {
    show(params) {
      this.wrapper = params.event.target.closest(".ag-root-wrapper");
      this.key = params.context.tooltipKeys?.[params.node.id]?.[params.colDef.field] ?? null;
      this.follow(params.event);
    },
    hide() {
      this.key = null;
    },
  },
};
</script>

<style>
.cell-tooltip {
  position: fixed;
  z-index: 1000;
  pointer-events: none;
  padding: 4px 8px;
  background-color: var(--ag-tooltip-background-color);
  color: var(--ag-tooltip-text-color);
  border: var(--ag-tooltip-border);
  border-radius: var(--ag-border-radius);
}
</style>
