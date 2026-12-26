from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.utils.html import strip_tags

from apps.contacts.forms import ContactForm
from apps.core.seo import absolute, build_seo

from .models import Product, ProductCategory


def product_list(request, category=None):
    qs = Product.objects.live().select_related("main_image", "category")
    categories = ProductCategory.objects.filter(is_active=True, parent__isnull=True)
    crumbs = [("محصولات", "/products/")]
    if category:
        qs = qs.filter(category__in=[category, *category.children.all()])
        crumbs.append((category.name, request.path))
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    seo = build_seo(request, category, title=category.name if category else "محصولات", description=getattr(category, "description", ""), breadcrumbs=crumbs)
    request.analytics_type = "product_list"
    return render(request, "frontend/products/list.html", {"page_obj": page, "categories": categories, "category": category, "seo": seo})


def category_detail(request, slug):
    return product_list(request, get_object_or_404(ProductCategory, slug=slug, is_active=True))


def product_schema(product):
    data = {"@context": "https://schema.org", "@type": "Product", "name": product.name,
            "description": strip_tags(product.short_description or product.description)[:500], "url": absolute(product.get_absolute_url())}
    if product.main_image:
        data["image"] = absolute(product.main_image.url)
    from apps.settings_manager.models import SiteSettings

    data["brand"] = {"@type": "Brand", "name": SiteSettings.load().site_name_fa}
    specs = [{"@type": "PropertyValue", "name": s.name, "value": f"{s.value} {s.unit}".strip()} for s in product.specifications.all()]
    if specs:
        data["additionalProperty"] = specs
    return data


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.live().select_related("category", "main_image", "video", "catalog"), slug=slug)
    crumbs = [("محصولات", "/products/")]
    if product.category:
        crumbs.append((product.category.name, product.category.get_absolute_url()))
    crumbs.append((product.name, request.path))
    seo = build_seo(request, product, title=product.name, description=product.short_description, image=product.main_image,
                    breadcrumbs=crumbs, schemas=[product_schema(product)], og_type="product")
    related = product.related_products.live().select_related("main_image")[:4] or Product.objects.live().filter(category=product.category).exclude(pk=product.pk).select_related("main_image")[:4]
    form = ContactForm(initial={"product": product.pk, "subject": f"درخواست اطلاعات: {product.name}", "request_type": "info"})
    request.analytics_type = "product"
    return render(request, "frontend/products/detail.html", {
        "product": product, "seo": seo, "related": related, "inquiry_form": form,
        "gallery": product.gallery.select_related("media", "media__poster"), "specs": product.specifications.all(), "features": product.features.all(),
    })
