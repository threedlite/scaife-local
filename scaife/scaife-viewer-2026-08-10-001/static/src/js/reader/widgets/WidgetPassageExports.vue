<template>
  <base-widget class="passage-exports">
    <span slot="header">Export Passage</span>
    <div slot="body">
      <template v-if="rightPassage">
        <p>
          <span class="side">L</span>
          <span class="links">
            as
            <a :href="getPassageUrl(leftPassage, 'text')">text</a>
            or
            <a :href="getPassageUrl(leftPassage, 'xml')">xml</a>
          </span>
        </p>
        <p>
          <span class="side">R</span>
          <span class="links">
            as
            <a :href="getPassageUrl(rightPassage, 'text')">text</a>
            or
            <a :href="getPassageUrl(rightPassage, 'xml')">xml</a>
          </span>
        </p>
      </template>
      <template v-else>
        <p>
          <span class="links">
            as
            <a :href="getPassageUrl(passage, 'text')">text</a>
            or
            <a :href="getPassageUrl(passage, 'xml')">xml</a>
          </span>
        </p>
      </template>
      <!-- Whole work as a facing-page PDF (sv_pdl/localpdf): source on the left-hand
           pages, translation facing it. Links only; the server builds on first request. -->
      <template v-if="pdfLinks.length">
        <p class="pdf-heading">Whole work as PDF</p>
        <p v-for="link in pdfLinks" :key="link.url" class="pdf-link">
          <a :href="link.url">{{ link.label }}</a>
          <a :href="link.sheets" class="sheets" title="A4 sheets, one spread each, for duplex printing">sheets</a>
        </p>
        <p class="pdf-note">Builds on first request; the page waits for a long work.</p>
      </template>
    </div>
  </base-widget>
</template>

<script>
export default {
  name: "widget-passage-exports",
  methods: {
    getPassageUrl(passage, format) {
      const baseURL = this.$router.options.base;
      return `${baseURL}library/passage/${passage.urn.toString()}/${format}/`;
    },
    pdfUrl(leftUrn, rightUrn) {
      const baseURL = this.$router.options.base;
      const left = leftUrn.toString();
      return rightUrn ? `${baseURL}library/pdf/${left}/with/${rightUrn.toString()}/` : `${baseURL}library/pdf/${left}/`;
    },
    pdfLink(label, leftUrn, rightUrn) {
      const url = this.pdfUrl(leftUrn, rightUrn);
      return { label, url, sheets: `${url}?output=sheets` };
    },
  },
  computed: {
    passage() {
      return this.$store.getters["reader/passage"];
    },
    leftPassage() {
      return this.$store.state.reader.leftPassage;
    },
    rightPassage() {
      return this.$store.state.reader.rightPassage;
    },
    leftText() {
      return this.$store.state.reader.leftText;
    },
    rightText() {
      return this.$store.state.reader.rightText;
    },
    versions() {
      return this.$store.state.reader.versions || [];
    },
    pdfLinks() {
      const left = this.leftText;
      if (!left || !left.urn) {
        return [];
      }
      const leftUrn = left.urn.toString();
      const labelOf = text => (text.metadata && text.metadata.label) || text.label || text.urn.toString().split('.').pop();
      const links = [];
      if (this.rightText && this.rightText.urn) {
        links.push(this.pdfLink(`${labelOf(left)} with ${labelOf(this.rightText)}`, leftUrn, this.rightText.urn));
        return links;
      }
      links.push(this.pdfLink(labelOf(left), leftUrn, null));
      this.versions
        .filter(v => v.urn !== leftUrn && v.kind === 'translation')
        .forEach(v => links.push(this.pdfLink(`with ${v.label}`, leftUrn, v.urn)));
      return links;
    },
  },
};
</script>

<style lang="scss" scoped>
.pdf-heading { margin-top: .75em; margin-bottom: .1em; font-weight: 600; }
.pdf-link { margin: 0 0 .1em; }
.sheets { margin-left: .5em; font-size: .85em; color: #666; }
.pdf-note { font-size: .8em; color: #777; margin-top: .2em; }
</style>
