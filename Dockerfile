# Start from the official nginx web server on Alpine, a very small Linux.
FROM nginx:stable-alpine

# Replace the default site settings with ours.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Replace the default page with the app. .dockerignore keeps highlights.js out.
RUN rm -rf /usr/share/nginx/html/*
COPY dist/ /usr/share/nginx/html/

# Refresh needs the Apple Books databases on the Mac, so hide it here.
# grep stops the build if the button was not found and hidden.
RUN sed -i 's/<button id="refresh">/<button id="refresh" hidden>/' /usr/share/nginx/html/index.html \
    && grep -q '<button id="refresh" hidden>' /usr/share/nginx/html/index.html
