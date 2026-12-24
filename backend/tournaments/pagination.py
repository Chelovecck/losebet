from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Пагинация, размер страницы задаётся параметром page_size."""

    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 200
