from django.urls import path, include
from rest_framework import routers
from common.frontend_errors import frontend_error

from editorial_system.page.views import PageViewSet
from editorial_system.info_box.views import InfoBoxViewSet, PublicInfoBoxViewSet
from editorial_system.photo.images import photo_variant, placement_image
from editorial_system.photo.views import PhotoViewSet, PhotoPlacementViewSet

router = routers.DefaultRouter()
router.register(r'pages', PageViewSet, basename='pages')
router.register(r'info-boxes', InfoBoxViewSet, basename='info-boxes')
router.register(r'public/info-boxes', PublicInfoBoxViewSet, basename='public-info-boxes')
router.register(r'photos', PhotoViewSet, basename='photos')
router.register(r'photo-placements', PhotoPlacementViewSet, basename='photo-placements')


urlpatterns = [
    path("frontend-errors/", frontend_error, name="frontend-error"),
    path("image/<slug:location>/<slug:size>/", placement_image, name="placement-image"),
    path("variant/<int:pk>/<slug:size>/", photo_variant, name="photo-variant"),
    path('', include(router.urls)),
]
