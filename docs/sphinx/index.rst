Lab Tracker - довідник Python API
=================================

Довідник згенеровано з docstring-ів пакета ``labtracker`` (Google-стиль, див.
``docs/coding-convention.md``). REST API описано окремо: контракт ``spec/api/openapi.yaml``
і HTML-довідник ``docs/reference/rest-api.html``. Загальну будову системи описано в
``docs/architecture.md``.

Залежності модулів: ``api`` → ``service`` → ``lifecycle`` / ``model`` / ``ordering`` /
``storage``; ``journal`` і ``config`` використовуються всіма шарами.

.. toctree::
   :maxdepth: 2
   :caption: Модулі

   api
   service
   domain
   infrastructure
