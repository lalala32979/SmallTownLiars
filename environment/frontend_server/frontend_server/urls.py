"""frontend_server URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf.urls import include, url
from django.urls import path
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static

from translator import views as translator_views

urlpatterns = [
    url(r'^$', translator_views.landing, name='landing'),
    url(r'^simulator/$', translator_views.simulator_launcher, name='simulator_launcher'),
    url(r'^simulator/play/$', translator_views.simulator_play, name='simulator_play'),
    url(r'^simulator/verify_llm/$', translator_views.simulator_verify_llm, name='simulator_verify_llm'),
    url(r'^simulator_home$', translator_views.home, name='home'),
    url(r'^process_environment/$', translator_views.process_environment, name='process_environment'),
    url(r'^update_environment/$', translator_views.update_environment, name='update_environment'),
    url(r'^process_environment_live/$', translator_views.process_environment_live, name='process_environment_live'),
    url(r'^update_environment_live/$', translator_views.update_environment_live, name='update_environment_live'),
    url(r'^simulator_status/$', translator_views.simulator_status, name='simulator_status'),
    url(r'^simulator/persona_detail/$', translator_views.simulator_persona_detail, name='simulator_persona_detail'),
    url(r'^detective_start/$', translator_views.detective_start, name='detective_start'),
    url(r'^detective_replay/$', translator_views.detective_replay, name='detective_replay'),
    url(r'^detective/play/$', translator_views.detective_play, name='detective_play'),
    url(r'^detective/(?P<sim_code>[\w-]+)/$', translator_views.detective_play, name='detective_home'),
    url(r'^detective/(?P<sim_code>[\w-]+)/accusation/$', translator_views.detective_accusation, name='detective_accusation'),
    url(r'^detective/(?P<sim_code>[\w-]+)/ending/$', translator_views.detective_ending, name='detective_ending'),
    url(r'^api/detective/new/$', translator_views.api_detective_new, name='api_detective_new'),
    url(r'^api/detective/state/$', translator_views.api_detective_state, name='api_detective_state'),
    url(r'^api/detective/briefing/$', translator_views.api_detective_briefing, name='api_detective_briefing'),
    url(r'^api/detective/briefing_ack/$', translator_views.api_detective_briefing_ack, name='api_detective_briefing_ack'),
    url(r'^api/detective/action/$', translator_views.api_detective_action, name='api_detective_action'),
    url(r'^api/detective/accuse/$', translator_views.api_detective_accuse, name='api_detective_accuse'),
    url(r'^api/detective/events/$', translator_views.api_detective_events, name='api_detective_events'),
    url(r'^path_tester/$', translator_views.path_tester, name='path_tester'),
    url(r'^path_tester_update/$', translator_views.path_tester_update, name='path_tester_update'),
    path('admin/', admin.site.urls),
]
