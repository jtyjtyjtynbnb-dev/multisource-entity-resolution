<script setup lang="ts">
import DatasetPanel from "../components/datasets/DatasetPanel.vue";
import MatchConfigPanel from "../components/matching/MatchConfigPanel.vue";
import ResultsPanel from "../components/results/ResultsPanel.vue";
</script>

<template>
  <main class="page">
    <section class="hero" aria-labelledby="hero-title">
      <div class="hero-copy">
        <p class="kicker">ENTITY RESOLUTION WORKBENCH</p>
        <h2 id="hero-title">把散落的数据，<br />接成可信的实体。</h2>
        <p class="hero-lead">
          导入两组异构数据，配置阻塞字段与匹配规则，逐条查看字段级证据，完成人工复核并导出结果。
        </p>
      </div>
      <ol class="flow" aria-label="工作流程">
        <li>
          <span class="flow-index">01</span>
          <strong>导入</strong>
          <small>CSV / JSON</small>
        </li>
        <li>
          <span class="flow-index">02</span>
          <strong>匹配</strong>
          <small>加权 + 阻塞</small>
        </li>
        <li>
          <span class="flow-index">03</span>
          <strong>复核</strong>
          <small>证据 + 审计</small>
        </li>
      </ol>
    </section>

    <section id="workspace" class="workspace" aria-label="关联工作区">
      <DatasetPanel />
      <MatchConfigPanel />
      <ResultsPanel />
    </section>
  </main>
</template>
