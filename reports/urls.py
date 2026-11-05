from django.urls import path
from . import views

urlpatterns = [
    # Public URLs
     # Landing page (root URL)
    path('', views.landing_page, name='landing_page'),
    
    # Reporter form
    path('reporter/', views.reporter_form, name='reporter_form'),
    
    # Authentication URLs
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # Incident URLs (view only)
    path('incident/view/<int:incident_id>/', views.view_incident_detail, name='incident_detail'),
    
    # Supervisor URLs (review only)
    path('supervisor/review/<int:incident_id>/', views.supervisor_review, name='supervisor_review'),
    path('admin/incidents/', views.incidents_list, name='incidents_list'),
    
    # Admin URLs (delete only)
    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/supervisors/add/', views.add_supervisor, name='add_supervisor'),
    path('admin/supervisors/edit/<int:supervisor_id>/', views.edit_supervisor, name='edit_supervisor'),
    path('admin/supervisors/delete/<int:supervisor_id>/', views.delete_supervisor, name='delete_supervisor'),
    path('admin/supervisors/', views.manage_supervisors, name='manage_supervisors'),
    path('admin/export/', views.export_incidents_excel, name='export_excel'),
    path('admin/incidents/delete/<int:incident_id>/', views.delete_incident, name='delete_incident'),
]