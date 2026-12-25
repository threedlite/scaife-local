from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from django.contrib import admin

from scaife_viewer.core.views import (
    CorporaReposView,
    CorpusMetadata,
    CTSApiGetPassageView,
    CTSApiGetValidReffView,
    LibraryCollectionVectorView,
    LibraryCollectionView,
    LibraryInfoView,
    LibraryPassageView,
    LibraryView,
    Reader,
    library_text_redirect,
    search,
)

from .localaudio.views import audio_clip as local_audio_clip
from .localaudio.views import audio_json as local_audio_json
from .localcomm.views import commentaries_json as local_commentaries_json
from .localdict.views import dictionaries_json as local_dictionaries_json
from .localdict.views import dictionary_entries as local_dictionary_entries
from .localcorpora.views import corpora as local_corpora
from .localcorpora.views import library_info as local_library_info
from .localcorpora.views import status as local_corpora_status
from .localcorpora.views import switch as local_corpora_switch
from .localpdf.views import pdf as local_pdf
from .localpdf.views import status as local_pdf_status
from .views import (
    search_json,  # moved from scaife_viewer.core for easier debugging
)
from .views import (
    about,
    app,
    home,
    licenses,
    morpheus_local,
    openapi_json,
    profile,
    swagger_ui,
)


api_patterns = (
    [
        path(
            "corpora/corpus-metadata/",
            CorpusMetadata.as_view(),
            name="corpora_corpus_metadata",
        ),
        path("corpora/repos/", CorporaReposView.as_view(), name="corpora_repos"),
        path("library/json/", LibraryView.as_view(format="json"), name="library"),
        path("library/json/info", LibraryInfoView.as_view(), name="library_info"),
        path(
            "library/vector/<str:urn>/",
            LibraryCollectionVectorView.as_view(),
            name="library_collection_vector",
        ),
        path(
            "library/passage/<str:urn>/json/",
            LibraryPassageView.as_view(format="json"),
            name="library_passage",
        ),
        path(
            "library/passage/<str:urn>/text/",
            LibraryPassageView.as_view(format="text"),
            name="library_passage_text",
        ),
        path(
            "library/passage/<str:urn>/xml/",
            LibraryPassageView.as_view(format="xml"),
            name="library_passage_xml",
        ),
        # Line-level audio (sv_pdl/localaudio). Declared before the generic
        # library/<urn>/ routes so "audio" is never parsed as a URN.
        path(
            "library/audio/clip/<slug:slug>/<str:urn>/<str:ref>/",
            local_audio_clip,
            name="audio_clip",
        ),
        path("library/audio/<str:urn>/json/", local_audio_json, name="audio"),
        path("library/commentaries/<str:urn>/json/", local_commentaries_json, name="commentaries"),
        path("library/dictionaries/json/", local_dictionaries_json, name="dictionaries"),
        # Facing-page PDF of a whole work (sv_pdl/localpdf). Declared before the generic
        # library/<urn>/ routes so "pdf" is never parsed as a URN.
        path("library/pdf/<str:left_urn>/with/<str:right_urn>/status/", local_pdf_status, name="pdf_pair_status"),
        path("library/pdf/<str:left_urn>/with/<str:right_urn>/", local_pdf, name="pdf_pair"),
        path("library/pdf/<str:left_urn>/status/", local_pdf_status, name="pdf_single_status"),
        path("library/pdf/<str:left_urn>/", local_pdf, name="pdf_single"),
        path(
            "library/dictionaries/<str:slug>/entries/",
            local_dictionary_entries,
            name="dictionary_entries",
        ),
        path(
            "library/<str:urn>/cts-api-xml/reffs/",
            CTSApiGetValidReffView.as_view(),
            name="library_cts_api_get_valid_reff",
        ),
        path(
            "library/<str:urn>/cts-api-xml/",
            CTSApiGetPassageView.as_view(),
            name="library_cts_api_xml",
        ),
        path(
            "library/<str:urn>/json/",
            LibraryCollectionView.as_view(format="json"),
            name="library_collection",
        ),
        path("search/json/", search_json, name="search"),
        path("morpheus/", morpheus_local, name="morpheus"),
    ],
    "api",
)

site_patterns = [
    path("", home, name="home"),
    path("about/", about, name="about"),
    # Which corpus set the viewer serves, and the toggle to the other (sv_pdl/localcorpora; README "Corpus sets").
    path("corpora/", local_corpora, name="corpora"),
    path("corpora/status/", local_corpora_status, name="corpora_status"),
    path("corpora/switch/", local_corpora_switch, name="corpora_switch"),
    # The library's api_version with the switch generation added, ahead of scaife_viewer.core's constant
    # one (api_patterns below), so the reader drops its cached library list when the front door moves.
    path("library/json/info", local_library_info, name="library_info"),
    path("admin/", admin.site.urls),
    path("account/", include("account.urls")),
    path("api/docs/", swagger_ui, name="swagger_ui"),
    path("api/openapi.json", openapi_json, name="openapi_json"),
    path("licenses/", licenses, name="licenses"),
    path("profile/", profile, name="profile"),
    path("search/", search, name="search"),
    path("reading/", include("sv_pdl.reading.urls")),
    path("openid/", include("oidc_provider.urls", namespace="oidc_provider")),
    path(".well-known/", include("letsencrypt.urls")),
]

scaife_viewer_patterns = [
    path("", include(api_patterns)),
    path("library/", LibraryView.as_view(format="html"), name="library"),
    path(
        "library/<str:urn>/",
        LibraryCollectionView.as_view(format="html"),
        name="library_collection",
    ),
    path(
        "library/<str:urn>/redirect/",
        library_text_redirect,
        name="library_text_redirect",
    ),
    path("reader/<str:urn>/", Reader.as_view(), name="reader"),
]

urlpatterns = (
    site_patterns + scaife_viewer_patterns + [
        path("atlas/", include("scaife_viewer.atlas.urls")),
        path("<path:path>/", app, name="app"),
    ]
)

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
