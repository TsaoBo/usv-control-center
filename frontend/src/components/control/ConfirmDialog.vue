<script setup lang="ts">
defineProps<{ title: string; message: string; confirmLabel: string }>()
const emit = defineEmits<{ confirm: []; cancel: [] }>()
</script>

<template>
  <!-- 不用 window.confirm 或 showModal：兩者都會讓 E-Stop 按不到 -->
  <Teleport to="body">
    <div class="overlay">
      <div class="dialog" role="dialog" :aria-label="title">
        <h2>{{ title }}</h2>
        <p>{{ message }}</p>
        <div class="actions">
          <button type="button" data-test="cancel" @click="emit('cancel')">取消</button>
          <button type="button" data-test="confirm" @click="emit('confirm')">
            {{ confirmLabel }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1500;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgb(0 0 0 / 40%);
}
.dialog {
  width: min(360px, 100% - 32px);
  padding: 16px 20px;
  border-radius: 8px;
  background: #fff;
}
.actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
