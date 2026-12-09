# GangFight en el navegador: sirve la versión WebGL del juego en http://localhost:8000.
# El juego corre en el navegador de quien lo abre, con su tarjeta gráfica y su teclado.
FROM nginx:1.27-alpine

# Versión web fijada a un commit de https://github.com/israSanchezFal/gangfight-web
ARG WEB_COMMIT=a82098d4a68166d87fba4b2a42421fc7ee63c0ea
ADD https://github.com/israSanchezFal/gangfight-web/archive/${WEB_COMMIT}.tar.gz /tmp/web.tar.gz
RUN rm -rf /usr/share/nginx/html/* \
    && tar -xzf /tmp/web.tar.gz -C /usr/share/nginx/html --strip-components=1 \
    && rm /tmp/web.tar.gz

COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8000
