<!--
the box of FailureTooltip (failure_tooltip.py): the tooltip of the grid cell under the pointer, next to the pointer
- a container only: each tooltip is a named slot, filled in Python with any NiceGUI elements. the box shows the one
  the hovered cell names, by its key in the grid's context, tooltipKeys
- one box for every cell: it stays open from cell to cell, only its content and place change, no delay, no flicker
- shown only over a cell with a tooltip, hidden over the others
- teleported into the hovered grid's .ag-root-wrapper: AG Grid's theme defines its variables there, so the box
  takes the colors of the theme's tooltip
- fixed at the pointer, the mouse goes through it to the cell below
- flipped to the pointer's other side when it would leave the window
-->
<template>
  <Teleport v-if="wrapper" :to="wrapper">
    <div v-show="key && $slots[key]" ref="box" class="cell-tooltip" :style="{ left: left + 'px', top: top + 'px' }">
      <slot v-if="key" :name="key"></slot>
    </div>
  </Teleport>
</template>

<script>
// pixels between the pointer and the box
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
    // the key of the cell's tooltip: the grid's context, by grid row id and column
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
