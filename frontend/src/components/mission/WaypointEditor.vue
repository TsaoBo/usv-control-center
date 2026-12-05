<script setup lang="ts">
import { computed } from 'vue'

import { MISSION_STATUS_LABELS } from '@/composables/useFormat'
import { HOLD_RANGE, NAME_MAX_LENGTH, SPEED_RANGE, useMissionStore } from '@/stores/mission'
import { useVesselStore } from '@/stores/vessel'

const mission = useMissionStore()
const vessel = useVesselStore()

const uploadHint = computed(() => {
  if (mission.status !== 'DRAFT' || mission.dirty) return '請先存檔（僅草稿可上傳）'
  if (vessel.status?.state !== 'IDLE') return '船在待命狀態才能上傳'
  return ''
})

// 清空欄位時給 NaN，讓驗證擋下，而不是默默變成 0
function numberFrom(event: Event): number {
  const { value } = event.target as HTMLInputElement
  return value === '' ? Number.NaN : Number(value)
}
</script>

<template>
  <section class="panel">
    <h2>
      航線編輯
      <span class="muted">
        {{ mission.status ? MISSION_STATUS_LABELS[mission.status] : '未存檔' }}
        <template v-if="mission.dirty">（有未存的修改）</template>
      </span>
    </h2>
    <p v-if="!mission.editable" class="muted">只有草稿可以修改。請「複製成新草稿」後再編輯。</p>

    <div class="row">
      <input
        :value="mission.name"
        :disabled="!mission.editable"
        data-test="name"
        :maxlength="NAME_MAX_LENGTH"
        placeholder="任務名稱"
        aria-label="任務名稱"
        @input="mission.setName(($event.target as HTMLInputElement).value)"
      />
      <label>
        <input
          type="checkbox"
          data-test="loop"
          :checked="mission.isLoop"
          :disabled="!mission.editable"
          @change="mission.setLoop(($event.target as HTMLInputElement).checked)"
        />
        循環航行
      </label>
    </div>

    <div v-if="mission.waypoints.length" class="table-scroll">
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th>速度 (m/s)</th>
            <th>停留 (秒)</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(wp, index) in mission.waypoints" :key="wp.key" data-test="waypoint-row">
            <td :title="`${wp.lat}, ${wp.lon}`">{{ index + 1 }}</td>
            <td>
              <input
                type="number"
                data-test="speed"
                step="0.1"
                :min="SPEED_RANGE.min"
                :max="SPEED_RANGE.max"
                :value="wp.speed_mps"
                :disabled="!mission.editable"
                :aria-label="`航點 ${index + 1} 速度`"
                @change="mission.updateWaypoint(index, { speed_mps: numberFrom($event) })"
              />
            </td>
            <td>
              <input
                type="number"
                data-test="hold"
                step="1"
                :min="HOLD_RANGE.min"
                :max="HOLD_RANGE.max"
                :value="wp.hold_sec"
                :disabled="!mission.editable"
                :aria-label="`航點 ${index + 1} 停留秒數`"
                @change="mission.updateWaypoint(index, { hold_sec: numberFrom($event) })"
              />
            </td>
            <td class="actions">
              <button
                type="button"
                data-test="up"
                title="上移"
                :disabled="!mission.editable || index === 0"
                @click="mission.moveWaypoint(index, -1)"
              >
                ↑
              </button>
              <button
                type="button"
                data-test="down"
                title="下移"
                :disabled="!mission.editable || index === mission.waypoints.length - 1"
                @click="mission.moveWaypoint(index, 1)"
              >
                ↓
              </button>
              <button
                type="button"
                data-test="remove"
                :disabled="!mission.editable"
                @click="mission.removeWaypoint(index)"
              >
                刪除
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <p v-if="mission.editable && mission.validationError" class="muted" data-test="validation">
      {{ mission.validationError }}
    </p>
    <p v-if="mission.error" class="error-text" role="alert">{{ mission.error }}</p>
    <p v-if="mission.notice" role="status">{{ mission.notice }}</p>

    <div class="row">
      <button
        type="button"
        data-test="save"
        :disabled="!mission.editable || mission.busy || !!mission.validationError"
        @click="mission.save()"
      >
        存檔
      </button>
      <button
        type="button"
        data-test="upload"
        :disabled="mission.busy || !!uploadHint"
        :title="uploadHint"
        @click="mission.upload()"
      >
        上傳航線
      </button>
      <button
        v-if="mission.currentId !== null"
        type="button"
        data-test="clone"
        :disabled="mission.busy"
        @click="mission.clone(mission.currentId)"
      >
        複製成新草稿
      </button>
    </div>
  </section>
</template>

<style scoped>
.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.row [data-test='name'] {
  flex: 1;
  min-width: 160px;
}
table {
  width: 100%;
  margin-top: 8px;
  border-collapse: collapse;
  text-align: center;
}
td input {
  width: 70px;
}
.actions {
  white-space: nowrap;
}
.actions button {
  padding: 1px 6px;
}
p {
  margin: 8px 0;
}
</style>
