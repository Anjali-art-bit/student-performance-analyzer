FROM php:8.3-cli
RUN docker-php-ext-install pdo_mysql && docker-php-ext-enable pdo_mysql
# mbstring is intentionally unnecessary: text limits use PHP's UTF-8-safe regex counter.
WORKDIR /app
COPY . .
CMD ["php", "-S", "0.0.0.0:8000", "-t", "public", "public/index.php"]
