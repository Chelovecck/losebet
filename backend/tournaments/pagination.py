from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Пагинация с настраиваемым размером страницы (для списков участников и команд)."""

    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 200
