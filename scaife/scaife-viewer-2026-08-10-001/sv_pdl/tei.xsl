<?xml version="1.0"?>
<xsl:stylesheet
  version="1.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:t="http://www.tei-c.org/ns/1.0"
  xmlns:py="urn:python-funcs"
  xmlns:v-popover="v-popover"
  exclude-result-prefixes="t py v-popover">

  <!-- this all comes from https://github.com/PerseusDL/perseus_nemo_ui/tree/master/perseus_nemo_ui/data/assets/static/xslt -->

  <xsl:output xml:space="default" method="html"/>

  <!-- glyphs -->
  <!-- <xsl:include href="teig.xsl" /> -->
  <xsl:template match="//g">
    <xsl:choose>
      <xsl:when test="@type='crux' or @type='cross'">
        <xsl:text>†</xsl:text>
      </xsl:when>
      <xsl:when test="@type='crosses'">
        <xsl:text>††</xsl:text>
      </xsl:when>
      <xsl:when test="@type='drachma'">
        <xsl:text>₯</xsl:text>
      </xsl:when>
      <xsl:when test="@type='year'">
        <xsl:text>L</xsl:text>
      </xsl:when>
      <xsl:when test="@type='stop'">
        <xsl:text>•</xsl:text>
      </xsl:when>
      <xsl:when test="@type = 'stauros'">
        <xsl:text>+</xsl:text>
      </xsl:when>
      <xsl:when test="@type = 'staurogram'">
        <xsl:text>⳨</xsl:text>
      </xsl:when>
      <xsl:when test="@type = 'leaf'">
        <xsl:text>❦</xsl:text>
      </xsl:when>
      <xsl:when test="@type = 'dipunct'">
        <xsl:text>:</xsl:text>
      </xsl:when>
      <xsl:when test="@type='apostrophe'">
        <xsl:text>’</xsl:text>
      </xsl:when>
      <xsl:when test="@type='check' or @type='check-mark'">
        <xsl:text>／</xsl:text>
      </xsl:when>
      <xsl:when test="@type='chirho'">
        <xsl:text>☧</xsl:text>
      </xsl:when>
      <xsl:when test="@type='dash'">
        <xsl:text>—</xsl:text>
      </xsl:when>
      <xsl:when test="@type='dipunct'">
        <xsl:text>∶</xsl:text>
      </xsl:when>
      <xsl:when test="@type='filled-circle'">
        <xsl:text>⦿</xsl:text>
      </xsl:when>
      <xsl:when test="@type='filler' and @rend='extension'">
        <xsl:text>―</xsl:text>
      </xsl:when>
      <xsl:when test="@type='latin-interpunct' or @type='middot' or @type='mid-punctus'">
        <xsl:text>·</xsl:text>
      </xsl:when>
      <xsl:when test="@type='monogram'">
        <span class="italic">
          <xsl:text>monogr.</xsl:text>
        </span>
      </xsl:when>
      <xsl:when test="@type='upper-brace-opening'">
        <xsl:text>⎧</xsl:text>
      </xsl:when>
      <xsl:when test="@type='center-brace-opening'">
        <xsl:text>⎨</xsl:text>
      </xsl:when>
      <xsl:when test="@type='lower-brace-opening'">
        <xsl:text>⎩</xsl:text>
      </xsl:when>
      <xsl:when test="@type='upper-brace-closing'">
        <xsl:text>⎫</xsl:text>
      </xsl:when>
      <xsl:when test="@type='center-brace-closing'">
        <xsl:text>⎬</xsl:text>
      </xsl:when>
      <xsl:when test="@type='lower-brace-closing'">
        <xsl:text>⎭</xsl:text>
      </xsl:when>
      <xsl:when test="@type='parens-upper-opening'">
        <xsl:text>⎛</xsl:text>
      </xsl:when>
      <xsl:when test="@type='parens-middle-opening'">
        <xsl:text>⎜</xsl:text>
      </xsl:when>
      <xsl:when test="@type='parens-lower-opening'">
        <xsl:text>⎝</xsl:text>
      </xsl:when>
      <xsl:when test="@type='parens-upper-closing'">
        <xsl:text>⎞</xsl:text>
      </xsl:when>
      <xsl:when test="@type='parens-middle-closing'">
        <xsl:text>⎟</xsl:text>
      </xsl:when>
      <xsl:when test="@type='parens-lower-closing'">
        <xsl:text>⎠</xsl:text>
      </xsl:when>
      <xsl:when test="@type = 'rho-cross'">
        <xsl:text>⳨</xsl:text>
      </xsl:when>
      <xsl:when test="@type='slanting-stroke'">
        <xsl:text>/</xsl:text>
      </xsl:when>
      <xsl:when test="@type='stauros'">
        <xsl:text>†</xsl:text>
      </xsl:when>
      <xsl:when test="@type='tachygraphic marks'">
        <span class="italic">
          <xsl:text>tachygr. marks</xsl:text>
        </span>
      </xsl:when>
      <xsl:when test="@type='tripunct'">
        <xsl:text>⋮</xsl:text>
      </xsl:when>
      <xsl:when test="@type='double-vertical-bar'">
        <xsl:text>‖</xsl:text>
      </xsl:when>
      <xsl:when test="@type='long-vertical-bar'">
        <xsl:text>|</xsl:text>
      </xsl:when>
      <xsl:when test="@type='x'">
        <xsl:text>☓</xsl:text>
      </xsl:when>
      <xsl:when test="@type='xs'">
        <xsl:text>☓</xsl:text>
        <xsl:text>☓</xsl:text>
        <xsl:text>☓</xsl:text>
        <xsl:text>☓</xsl:text>
        <xsl:text>☓</xsl:text>
      </xsl:when>
      <xsl:when test="@type='milliaria'">
        <xsl:text>ↀ</xsl:text>
      </xsl:when>
      <xsl:when test="@type='leaf'">
        <xsl:text>❦</xsl:text>
      </xsl:when>
      <xsl:when test="@type='palm'">
        <xsl:text>††</xsl:text>
      </xsl:when>
      <xsl:when test="@type='star'">
        <xsl:text>*</xsl:text>
      </xsl:when>
      <xsl:when test="@type='interpunct'">
        <xsl:text>·</xsl:text>
      </xsl:when>
      <xsl:when test="@type='sestertius'">
        <xsl:text>𐆘</xsl:text>
      </xsl:when>
      <xsl:when test="@type='denarius'">
        <xsl:text>𐆖</xsl:text>
      </xsl:when>
      <xsl:when test="@type='barless-A'">
        <xsl:text>Λ</xsl:text>
      </xsl:when>
      <xsl:when test="@type='dot'">
        <xsl:text>.</xsl:text>
      </xsl:when>
      <xsl:when test="@type='stop'">
        <xsl:text>•</xsl:text>
      </xsl:when>
      <xsl:when test="@type='crux' or @type='cross'">
        <xsl:text>†</xsl:text>
      </xsl:when>
      <xsl:otherwise>
        <span class="smaller" style="font-style:italic;">
          <xsl:text>(symbol: </xsl:text>
          <xsl:value-of select="@type"/>
          <xsl:text>)</xsl:text>
        </span>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
  <!-- edition -->

  <!-- <xsl:include href="edition.xsl" />   -->
  <!-- the edition container: the division typed edition, or a top division of the body of any other type
       (commentary, scholia …) whose n is the edition's CTS URN: the cited text is inside it, as the
       library resolves it, so the reader and the PDF export show it; a typed top division without the
       URN (apparatus, praefatio, an editor's commentary beside the edition) stays out, below -->
  <xsl:template match="t:div[@type = 'edition'] | t:body/t:div[not(@type = 'edition') and not(@type = 'translation') and not(@type = 'textpart') and starts-with(@n, 'urn:cts:')]">
    <div id="edition">
      <xsl:attribute name="class">
        <xsl:text>edition lang_</xsl:text>
        <xsl:value-of select="@xml:lang"/>
      </xsl:attribute>
      <xsl:apply-templates/>
    </div>
  </xsl:template>

  <xsl:template match="t:div[@type='textpart']|t:l">
    <xsl:element name="text-part">
      <xsl:attribute name="class">
        <xsl:value-of select="@subtype" />
        <xsl:if test="count(descendant::t:div[@type='textpart']|descendant::t:l[not(parent::t:quote)])=0"> leaf o</xsl:if>
      </xsl:attribute>
      <xsl:if test="@n">
        <xsl:attribute name="reference">
          <xsl:for-each select="ancestor::t:div[@type='textpart']/@n">
            <xsl:value-of select="concat(., '.')" />
          </xsl:for-each>
          <xsl:value-of select="@n" />
        </xsl:attribute>
      </xsl:if>
      <xsl:if test="@corresp">
        <xsl:attribute name="corresp"><xsl:value-of select="@corresp"/></xsl:attribute>
      </xsl:if>
      <xsl:if test="@xml:lang">
        <xsl:attribute name="lang"><xsl:value-of select="@xml:lang"/></xsl:attribute>
      </xsl:if>
      <xsl:apply-templates/>
    </xsl:element>
  </xsl:template>

  <xsl:template match="t:w">
    <xsl:element name="span">
      <xsl:attribute name="class">w</xsl:attribute>
      <xsl:apply-templates/>
    </xsl:element>
  </xsl:template>

  <xsl:template match="t:phr">
    <xsl:element name="span">
      <xsl:attribute name="class">phr</xsl:attribute>
      <xsl:apply-templates/>
    </xsl:element>
  </xsl:template>

  <xsl:template match="t:quote">
    <xsl:element name="blockquote">
      <xsl:apply-templates/>
    </xsl:element>
  </xsl:template>

  <xsl:template match="t:figure" />

  <xsl:template match="t:lg">
    <div class="lg"><xsl:apply-templates/></div>
  </xsl:template>

  <xsl:template match="t:seg">
    <xsl:element name="span">
      <xsl:attribute name="class">seg</xsl:attribute>
      <xsl:attribute name="value"><xsl:value-of select="@n"/></xsl:attribute>
      <xsl:apply-templates/>
    </xsl:element>
  </xsl:template>

  <xsl:template match="t:pb">
    <div class="pb"><xsl:value-of select="@n"/></div>
  </xsl:template>

  <xsl:template match="t:milestone">
    <div class="milestone"><xsl:value-of select="@n"/></div>
  </xsl:template>

  <xsl:template match="t:p">
    <p>
      <xsl:if test="@xml:lang">
        <xsl:attribute name="lang"><xsl:value-of select="@xml:lang"/></xsl:attribute>
      </xsl:if>
      <xsl:apply-templates/>
    </p>
  </xsl:template>

  <xsl:template match="text()">
    <xsl:variable name="node" select="." />
    <xsl:for-each select="py:tokens(.)">
      <xsl:choose>
        <xsl:when test="py:token_type(.) = 'w'">
          <xsl:element name="t">
            <xsl:attribute name="t">w</xsl:attribute>
            <xsl:attribute name="w"><xsl:value-of select="." /></xsl:attribute>
            <xsl:attribute name="i"><xsl:value-of select="py:token_index(.)" /></xsl:attribute>
            <xsl:attribute name="o"><xsl:value-of select="py:token_offset(.)" /></xsl:attribute>
            <xsl:value-of select="." />
          </xsl:element>
        </xsl:when>
        <xsl:when test="py:token_type(.) = 'p'">
          <xsl:element name="t">
            <xsl:attribute name="t">p</xsl:attribute>
            <xsl:attribute name="w"><xsl:value-of select="." /></xsl:attribute>
            <xsl:attribute name="i"><xsl:value-of select="py:token_index(.)" /></xsl:attribute>
            <xsl:attribute name="o"><xsl:value-of select="py:token_offset(.)" /></xsl:attribute>
            <xsl:value-of select="." />
          </xsl:element>
        </xsl:when>
        <xsl:when test="py:token_type(.) = 's'">
          <xsl:choose>
            <xsl:when test="contains(., '&#10;')"><xsl:text>&#10;</xsl:text></xsl:when>   <!-- a line end of the file is kept as one, for the PDF build -->
            <xsl:otherwise><xsl:text> </xsl:text></xsl:otherwise>
          </xsl:choose>
        </xsl:when>
      </xsl:choose>
    </xsl:for-each>
  </xsl:template>

  <xsl:template match="t:name[not(t:placeName)]">
    <span class="name"><xsl:value-of select="."/></span>
  </xsl:template>

  <xsl:template match="t:name[t:placeName]">
    <a>
      <xsl:attribute name="class">placeName</xsl:attribute>
      <xsl:attribute name="v-popover:bottom">
        {content: `<xsl:value-of select="t:reg"/>`, trigger: 'click'}
      </xsl:attribute>
      <xsl:value-of select="t:placeName"/>
    </a>
  </xsl:template>

  <!-- an edition's line break: nothing when it falls inside a word (break="no"); in prose a newline, which the
       reader shows as a space and the PDF build reads as the printed line end it is (a word broken there with a
       hyphen is joined); inside a verse line, a line group or a heading a line break -->
  <xsl:template match="t:lb[@break='no']" priority="2"/>
  <xsl:template match="t:lb[not(ancestor::t:l or ancestor::t:lg or ancestor::t:head)]" priority="1">
    <xsl:text>&#10;</xsl:text>
  </xsl:template>
  <xsl:template match="t:lb">
    <br/>
  </xsl:template>

  <xsl:template match="t:ex">
  	<span class="ex">
    	<xsl:text>(</xsl:text><xsl:value-of select="." /><xsl:text>)</xsl:text>
    </span>
  </xsl:template>

  <xsl:template match="t:abbr">
  	<span class="abbr">
    	<xsl:text></xsl:text><xsl:value-of select="." /><xsl:text></xsl:text>
    </span>
  </xsl:template>

  <xsl:template match="t:bibl">
    <xsl:element name="cite">
      <xsl:if test="@n">
        <xsl:attribute name="data-ref">
          <xsl:value-of select="@n" />
        </xsl:attribute>
      </xsl:if>
      <xsl:value-of select="." />
    </xsl:element>
  </xsl:template>

  <xsl:template match="t:gap">
    <span class="gap">
      <xsl:choose>
        <xsl:when test="@quantity and @unit='character'">
          <xsl:value-of select="string(@quantity)" />
        </xsl:when>
        <xsl:otherwise>
          <xsl:text>⋯</xsl:text>
        </xsl:otherwise>
      </xsl:choose>

    </span>
  </xsl:template>

  <!-- text the encoder tagged as another language (an editor's Latin ascription or note): the tag is kept
       as `lang`, so the PDF export knows no translation is owed for it -->
  <xsl:template match="t:foreign">
    <span class="foreign">
      <xsl:if test="@xml:lang">
        <xsl:attribute name="lang"><xsl:value-of select="@xml:lang"/></xsl:attribute>
      </xsl:if>
      <xsl:apply-templates/>
    </span>
  </xsl:template>

  <xsl:template match="t:head">
    <div class="head">
      <xsl:apply-templates/>
    </div>
  </xsl:template>

  <!-- a paragraph or anonymous block holding only a title is the editor's heading over a group
       (a section's title in capitals, "DE DEMOSTHENE I" over testimonia); the translate_kit reads it
       as a heading, so the PDF export sets it above the division's first passage on both sides -->
  <xsl:template match="t:p[t:title and normalize-space(.) = normalize-space(t:title)] | t:ab[t:title and normalize-space(.) = normalize-space(t:title)]" priority="2">
    <div class="head">
      <xsl:apply-templates/>
    </div>
  </xsl:template>

  <xsl:template match="t:head/t:title">
    <div class="title">
      <xsl:apply-templates/>
    </div>
  </xsl:template>

  <xsl:template match="t:sp">
    <div class="speak">
      <xsl:apply-templates/>
    </div>
  </xsl:template>

  <xsl:template match="t:said">
    <div class="said">
      <xsl:apply-templates/>
    </div>
  </xsl:template>

  <xsl:template match="t:label">
    <span class="label">
      <xsl:apply-templates/>
    </span>
  </xsl:template>

  <xsl:template match="t:speaker">
    <span class="speaker">
      <xsl:apply-templates/>
    </span>
  </xsl:template>

  <xsl:template match="t:supplied">
    <span>
      <xsl:attribute name="class">supplied supplied_<xsl:value-of select='@cert' /></xsl:attribute>
      <xsl:text>[</xsl:text>
      <xsl:apply-templates/><xsl:if test="@cert = 'low'"><xsl:text>?</xsl:text></xsl:if>
      <xsl:text>]</xsl:text>
    </span>
  </xsl:template>

  <xsl:template match="t:note">
    <a>
      <xsl:attribute name="class">note</xsl:attribute>
      <xsl:attribute name="v-popover:bottom">
        {content: `<xsl:apply-templates/>`, trigger: 'click'}
      </xsl:attribute>
      <xsl:text>[*]</xsl:text>
    </a>
  </xsl:template>

  <xsl:template match="t:choice">
    <span class="choice">
      <xsl:attribute name="title">
        <xsl:value-of select="reg" />
      </xsl:attribute>
      <xsl:value-of select="orig" /><xsl:text> </xsl:text>
    </span>
  </xsl:template>

  <xsl:template match="t:unclear">
    <span class="unclear"><xsl:value-of select="." /></span>
  </xsl:template>

  <!-- text the edition's editor struck out: braces, the Leiden sign for an editor's deletion (supplied text has the brackets) -->
  <xsl:template match="t:del">
    <span class="del"><xsl:text>{</xsl:text><xsl:apply-templates/><xsl:text>}</xsl:text></span>
  </xsl:template>

  <!-- <xsl:include href="translation.xsl" /> -->

  <xsl:template match="//t:div[@type = 'translation']">
    <div>
      <xsl:attribute name="id">
        <xsl:text>translation</xsl:text>
        <xsl:if test="@xml:lang"><xsl:text>_</xsl:text></xsl:if>
        <xsl:value-of select="@xml:lang"/>
      </xsl:attribute>

      <xsl:attribute name="class">
        <xsl:text>translation lang_</xsl:text>
        <xsl:value-of select="@xml:lang"/>
      </xsl:attribute>

      <xsl:apply-templates/>

    </div>
  </xsl:template>

  <!-- others: just remove for now -->

  <!-- <xsl:include href="teiHeader.xsl" /> -->
  <xsl:template match="//t:teiHeader" />

  <!-- <xsl:include href="facsimile.xsl" /> -->
  <xsl:template match="//t:facsimile" />

  <!-- <xsl:include href="text.xsl" /> -->
  <xsl:template match="t:div[not(@type = 'edition') and not(@type = 'translation') and not(@type= 'textpart') and not(parent::t:body and starts-with(@n, 'urn:cts:'))]" />

</xsl:stylesheet>
