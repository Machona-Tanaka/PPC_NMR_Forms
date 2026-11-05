from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings
from django.db import connection
from django.db.models import Q
from django.utils import timezone
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from datetime import datetime, timedelta
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from .models import *

def reporter_form(request):
    """Reporter form interface - no Django forms used"""
    # Get all active supervisors for the dropdown
    supervisors = Supervisor.objects.filter(is_active=True)
    
    if request.method == 'POST':
        try:
            # Extract data from POST request
            name = request.POST.get('name')
            job_title = request.POST.get('job_title')
            date_of_report = request.POST.get('date_of_report')
            time_of_report = request.POST.get('time_of_report')
            supervisor_id = request.POST.get('supervisor_id')
            photo_caption = request.POST.get('photo_caption', '')
            
            # Get supervisor object
            supervisor = None
            if supervisor_id:
                try:
                    supervisor = Supervisor.objects.get(id=supervisor_id)
                except Supervisor.DoesNotExist:
                    pass
            
            # Near miss details
            date_of_near_miss = request.POST.get('date_of_near_miss')
            time_of_near_miss = request.POST.get('time_of_near_miss')
            location = request.POST.get('location')
            equipment_involved = request.POST.get('equipment_involved')
            
            # Description
            description = request.POST.get('description')
            
            # Immediate action
            action_taken = request.POST.get('action_taken')
            
            # Potential consequences
            consequences = request.POST.get('consequences')
            
            # Preventive measures
            preventive_measure = request.POST.get('preventive_measure')
            
            # Handle photo upload
            photo = request.FILES.get('incident_photo')
            
            # Save to database using models
            # Create Reporter
            reporter = Reporter.objects.create(
                name=name,
                job_title=job_title,
                date_of_report=date_of_report,
                time_of_report=time_of_report,
                supervisor=supervisor
            )
            
            # Create NearMissIncident with photo
            incident = NearMissIncident.objects.create(
                reporter=reporter,
                date_of_near_miss=date_of_near_miss,
                time_of_near_miss=time_of_near_miss,
                location=location,
                equipment_involved=equipment_involved,
                status='pending',
                photo=photo,  # Save the uploaded photo
                photo_caption=photo_caption
            )
            
            # Create related records
            IncidentDescription.objects.create(incident=incident, description=description)
            ImmediateAction.objects.create(incident=incident, action_taken=action_taken)
            PotentialConsequences.objects.create(incident=incident, consequence=consequences)
            PreventiveMeasures.objects.create(incident=incident, measure=preventive_measure)
            
            # Link to the login page by the incident id
            incidentId = incident.incident_id
            url_link = request.build_absolute_uri(f'/incident/view/{incidentId}/')
            login_link = request.build_absolute_uri('/login/')

            # Send email notification to the assigned supervisor only
            if supervisor and supervisor.is_active:
                subject = f"New Near Miss Report - #{incident.incident_id}"
                
                # HTML styled message
                html_message = f"""
                <div style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto; border: 1px solid #e0e0e0;">
                    <div style="background: #000000; padding: 15px; text-align: center; border-bottom: 3px solid #dc2626;">
                        <h2 style="color: white; margin: 0;">🏭 PPC Cements</h2>
                        <p style="color: #9ca3af; margin: 5px 0 0; font-size: 12px;">Near Miss Reporting System</p>
                    </div>
                    
                    <div style="padding: 20px;">
                        <p style="color: #dc2626; font-weight: bold; margin-bottom: 15px;">⚠️ New Near Miss Report</p>
                        
                        <p>Dear <strong>{supervisor.name}</strong>,</p>
                        
                        <p>A new near miss has been reported by <strong>{name}</strong> ({job_title}) and requires your review.</p>
                        
                        <div style="background: #f9fafb; padding: 12px; margin: 15px 0; border-left: 3px solid #dc2626;">
                            <p style="margin: 5px 0;"><strong>📅 Date:</strong> {date_of_near_miss}</p>
                            <p style="margin: 5px 0;"><strong>📍 Location:</strong> {location}</p>
                            <p style="margin: 5px 0;"><strong>🆔 Report ID:</strong> #{incident.incident_id}</p>
                        </div>
                        
                        <div style="text-align: center; margin: 20px 0;">
                            <a href="{url_link}" style="background: #dc2626; color: white; padding: 10px 20px; text-decoration: none; display: inline-block; font-weight: bold;">View Report</a>
                        </div>
                        
                        <p style="font-size: 12px; color: #6b7280; text-align: center; margin-top: 20px;">
                            <a href="{login_link}" style="color: #dc2626;">Login to Dashboard</a> | PPC Zimbabwe Operations
                        </p>
                    </div>
                </div>
                """
                
                # Plain text version for email clients that don't support HTML
                plain_message = f"""
                PPC Cements - New Near Miss Report
                
                Dear {supervisor.name},
                
                A new near miss has been reported by {name} ({job_title}) and requires your review.
                
                Report ID: #{incident.incident_id}
                Date: {date_of_near_miss}
                Location: {location}
                
                View the full report: {url_link}
                Login to dashboard: {login_link}
                
                PPC Zimbabwe Operations | Quality Cement | Safety First
                """
                
                send_mail(
                    subject, 
                    plain_message, 
                    settings.DEFAULT_FROM_EMAIL, 
                    [supervisor.email], 
                    fail_silently=False,
                    html_message=html_message
                )
            return render(request, 'reports/success.html', {'message': 'Report submitted successfully!'})
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return render(request, 'reports/success.html', {'message': f'Error: {str(e)}'})
    
    return render(request, 'reports/reporter_form.html', {'supervisors': supervisors})

@login_required(login_url='/login/')
def supervisor_review(request, incident_id):
    """Supervisor review page - ONLY supervisors can review, admins cannot"""
    # Get the incident
    incident = get_object_or_404(NearMissIncident, incident_id=incident_id)
    
    # Check if user is a supervisor (has supervisor profile) and NOT an admin
    # Admin users are NOT allowed to review
    if hasattr(request.user, 'supervisor') and not request.user.is_superuser:
        supervisor = request.user.supervisor
        
        # Verify this incident belongs to their team
        if incident.reporter.supervisor != supervisor:
            context = {
                'is_superuser': request.user.is_superuser,
                'is_supervisor': hasattr(request.user, 'supervisor'),
                'user': request.user,
                'error_message': 'You can only review incidents from your team members.'
            }
            return render(request, 'reports/unauthorized.html', context, status=403)
        
        # Allow review - get related data
        reporter = incident.reporter
        description = IncidentDescription.objects.filter(incident=incident).first()
        action = ImmediateAction.objects.filter(incident=incident).first()
        consequences = PotentialConsequences.objects.filter(incident=incident).first()
        preventive_measure = PreventiveMeasures.objects.filter(incident=incident).first()
        
        if request.method == 'POST':
            try:
                supervisor_name = request.POST.get('supervisor_name')
                date_reviewed = request.POST.get('date_reviewed')
                comments = request.POST.get('comments')
                decision = request.POST.get('decision')
                
                # Save supervisor review
                SupervisorReview.objects.create(
                    incident=incident,
                    supervisor_name=supervisor_name,
                    date_reviewed=date_reviewed,
                    comments=comments
                )
                
                # Update incident status
                incident.status = decision
                incident.save()
                
                return redirect('incidents_list')
                
            except Exception as e:
                return render(request, 'reports/supervisor_review.html', {
                    'incident': incident,
                    'reporter': reporter,
                    'description': description,
                    'action': action,
                    'consequences': consequences,
                    'preventive_measure': preventive_measure,
                    'error': str(e)
                })
        
        return render(request, 'reports/supervisor_review.html', {
            'incident': incident,
            'reporter': reporter,
            'description': description,
            'action': action,
            'consequences': consequences,
            'preventive_measure': preventive_measure,
        })
    else:
        # User is either not a supervisor or is an admin
        # Show unauthorized page
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user,
            'error_message': 'Only supervisors can review incidents. Admins can only view and delete reports.'
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
  
@login_required(login_url='/login/')
def admin_dashboard(request):
    """Admin dashboard - accessible only by superusers"""
    # Check if user is superuser
    if not request.user.is_superuser:
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    pending_count = NearMissIncident.objects.filter(status='pending').count()
    approved_count = NearMissIncident.objects.filter(status='approved').count()
    disapproved_count = NearMissIncident.objects.filter(status='disapproved').count()
    total_incidents = NearMissIncident.objects.count()
    
    recent_incidents = NearMissIncident.objects.order_by('-date_of_near_miss')[:5]
    
    # Get statistics by supervisor
    supervisor_stats = []
    supervisors = Supervisor.objects.filter(is_active=True)
    for supervisor in supervisors:
        reporter_ids = Reporter.objects.filter(supervisor=supervisor).values_list('reporter_id', flat=True)
        incidents = NearMissIncident.objects.filter(reporter_id__in=reporter_ids)
        supervisor_stats.append({
            'name': supervisor.name,
            'total': incidents.count(),
            'pending': incidents.filter(status='pending').count(),
            'approved': incidents.filter(status='approved').count(),
            'disapproved': incidents.filter(status='disapproved').count()
        })
    
    context = {
        'pending_count': pending_count,
        'approved_count': approved_count,
        'disapproved_count': disapproved_count,
        'total_incidents': total_incidents,
        'recent_incidents': recent_incidents,
        'supervisor_stats': supervisor_stats,
        'is_superuser': request.user.is_superuser,
        'is_supervisor': hasattr(request.user, 'supervisor'),
    }
    return render(request, 'reports/admin_dashboard.html', context)

@login_required(login_url='/login/')
def manage_supervisors(request):
    """List all supervisors - accessible only by superusers"""
    # Check if user is superuser
    if not request.user.is_superuser:
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    if request.method == 'POST':
        # Handle search query
        search_query = request.POST.get('search', '').strip()
        if search_query:
            supervisors = Supervisor.objects.filter(
                Q(name__icontains=search_query) |
                Q(user__username__icontains=search_query) |
                Q(email__icontains=search_query)
            )
        else:
            supervisors = Supervisor.objects.all()
    else:
        supervisors = Supervisor.objects.all()
    return render(request, 'reports/supervisor_list.html', {'supervisors': supervisors})

@login_required(login_url='/login/')
def add_supervisor(request):
    """Add a new supervisor - accessible only by superusers"""
    # Check if user is superuser
    if not request.user.is_superuser:
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    if request.method == 'POST':
        try:
            username = request.POST.get('username')
            password = request.POST.get('password')
            name = request.POST.get('name')
            email = request.POST.get('email')
            phone = request.POST.get('phone')
            
            # Create user
            user = User.objects.create_user(username=username, password=password, email=email)
            user.is_staff = True
            user.save()
            
            # Create supervisor profile
            supervisor = Supervisor.objects.create(
                user=user,
                name=name,
                email=email,
                phone=phone,
                is_active=True
            )
            
            return redirect('manage_supervisors')
        except Exception as e:
            return render(request, 'reports/supervisor_form.html', {'error': str(e)})
    
    return render(request, 'reports/supervisor_form.html')

@login_required(login_url='/login/')
def edit_supervisor(request, supervisor_id):
    """Edit supervisor - accessible only by superusers"""
    # Check if user is superuser
    if not request.user.is_superuser:
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    supervisor = get_object_or_404(Supervisor, id=supervisor_id)
    
    if request.method == 'POST':
        try:
            supervisor.name = request.POST.get('name')
            supervisor.email = request.POST.get('email')
            supervisor.phone = request.POST.get('phone')
            supervisor.save()
            
            # Update user email
            supervisor.user.email = request.POST.get('email')
            supervisor.user.save()
            
            # Update password if provided
            password = request.POST.get('password')
            if password:
                supervisor.user.set_password(password)
                supervisor.user.save()
            
            return redirect('manage_supervisors')
        except Exception as e:
            return render(request, 'reports/supervisor_form.html', {'supervisor': supervisor, 'error': str(e)})
    
    return render(request, 'reports/supervisor_form.html', {'supervisor': supervisor})

@login_required(login_url='/login/')
def delete_supervisor(request, supervisor_id):
    """Delete supervisor - accessible only by superusers"""
    # Check if user is superuser
    if not request.user.is_superuser:
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    supervisor = get_object_or_404(Supervisor, id=supervisor_id)
    if request.method == 'POST':
        user = supervisor.user
        supervisor.delete()
        user.delete()
        return redirect('manage_supervisors')
    return render(request, 'reports/confirm_delete.html', {'supervisor': supervisor})

@login_required(login_url='/login/')
def incidents_list(request):
    """View incidents with pagination - accessible by supervisors and admins"""
    # Check if user has permission
    if not (request.user.is_superuser or hasattr(request.user, 'supervisor')):
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    # Get filter parameters
    status_filter = request.GET.get('status', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    # Base queryset
    if hasattr(request.user, 'supervisor') and not request.user.is_superuser:
        # Supervisor - only see their team's incidents
        supervisor = request.user.supervisor
        reporters = Reporter.objects.filter(supervisor=supervisor)
        incidents = NearMissIncident.objects.filter(reporter__in=reporters)
    else:
        # Admin - see all incidents (view only, cannot review)
        incidents = NearMissIncident.objects.all()
    
    # Apply filters
    if status_filter:
        incidents = incidents.filter(status=status_filter)
    
    if date_from:
        incidents = incidents.filter(date_of_near_miss__gte=date_from)
    
    if date_to:
        incidents = incidents.filter(date_of_near_miss__lte=date_to)
    
    # Order by date
    incidents = incidents.order_by('-date_of_near_miss')
    
    # Pagination
    items_per_page = request.GET.get('per_page', settings.ITEMS_PER_PAGE)
    paginator = Paginator(incidents, items_per_page)
    page = request.GET.get('page', 1)
    
    try:
        incidents_page = paginator.page(page)
    except PageNotAnInteger:
        incidents_page = paginator.page(1)
    except EmptyPage:
        incidents_page = paginator.page(paginator.num_pages)
    
    # Calculate page range for display
    page_range = range(max(1, incidents_page.number - 2), min(paginator.num_pages + 1, incidents_page.number + 3))
    
    context = {
        'incidents': incidents_page,
        'is_superuser': request.user.is_superuser,
        'is_supervisor': hasattr(request.user, 'supervisor'),
        'status_filter': status_filter,
        'date_from': date_from,
        'date_to': date_to,
        'paginator': paginator,
        'page_range': page_range,
        'items_per_page': items_per_page,
        'total_count': incidents.count(),
    }
    return render(request, 'reports/incidents_list.html', context)

@login_required(login_url='/login/')
def incidents_list(request):
    """View incidents with pagination - accessible by supervisors and admins"""
    # Check if user has permission
    if not (request.user.is_superuser or hasattr(request.user, 'supervisor')):
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    # Get filter parameters
    status_filter = request.GET.get('status', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    
    # Base queryset
    if hasattr(request.user, 'supervisor') and not request.user.is_superuser:
        # Supervisor - only see their team's incidents
        supervisor = request.user.supervisor
        reporters = Reporter.objects.filter(supervisor=supervisor)
        incidents = NearMissIncident.objects.filter(reporter__in=reporters)
        incidents = incidents.exclude(status='Approved')
    else:
        # Admin - see all incidents (view only, cannot review)
        incidents = NearMissIncident.objects.all()
    
    # Apply filters
    if status_filter:
        incidents = incidents.filter(status=status_filter)
    
    if date_from:
        incidents = incidents.filter(date_of_near_miss__gte=date_from)
    
    if date_to:
        incidents = incidents.filter(date_of_near_miss__lte=date_to)
        
    
    # Order by date
    incidents = incidents.order_by('-date_of_near_miss')
    
    # Pagination
    items_per_page = request.GET.get('per_page', settings.ITEMS_PER_PAGE)
    paginator = Paginator(incidents, items_per_page)
    page = request.GET.get('page', 1)
    
    try:
        incidents_page = paginator.page(page)
    except PageNotAnInteger:
        incidents_page = paginator.page(1)
    except EmptyPage:
        incidents_page = paginator.page(paginator.num_pages)
    
    # Calculate page range for display
    page_range = range(max(1, incidents_page.number - 2), min(paginator.num_pages + 1, incidents_page.number + 3))
    
    context = {
        'incidents': incidents_page,
        'is_superuser': request.user.is_superuser,
        'is_supervisor': hasattr(request.user, 'supervisor'),
        'status_filter': status_filter,
        'date_from': date_from,
        'date_to': date_to,
        'paginator': paginator,
        'page_range': page_range,
        'items_per_page': items_per_page,
        'total_count': incidents.count(),
    }
    return render(request, 'reports/incidents_list.html', context)

@login_required(login_url='/login/')
def delete_incident(request, incident_id):
    """Delete incident - accessible only by admin (superuser)"""
    # Check if user is superuser
    if not request.user.is_superuser:
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user,
            'error_message': 'Only administrators can delete reports.'
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    incident = get_object_or_404(NearMissIncident, incident_id=incident_id)
    
    if request.method == 'POST':
        try:
            # Delete related records
            IncidentDescription.objects.filter(incident=incident).delete()
            ImmediateAction.objects.filter(incident=incident).delete()
            PotentialConsequences.objects.filter(incident=incident).delete()
            PreventiveMeasures.objects.filter(incident=incident).delete()
            SupervisorReview.objects.filter(incident=incident).delete()
            
            # Get reporter before deleting incident
            reporter = incident.reporter
            
            # Delete incident
            incident.delete()
            
            # Delete reporter if no other incidents
            if NearMissIncident.objects.filter(reporter=reporter).count() == 0:
                reporter.delete()
            
            return redirect('incidents_list')
        except Exception as e:
            return render(request, 'reports/confirm_delete.html', {
                'incident': incident,
                'error': str(e)
            })
    
    return render(request, 'reports/confirm_delete.html', {'incident': incident})

@login_required(login_url='/login/')
def view_incident_detail(request, incident_id):
    """View incident details - accessible by both admin and supervisor (view only)"""
    # Check if user has permission
    if not (request.user.is_superuser or hasattr(request.user, 'supervisor')):
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    incident = get_object_or_404(NearMissIncident, incident_id=incident_id)
    
    # For supervisors, verify this incident belongs to their team
    if hasattr(request.user, 'supervisor') and not request.user.is_superuser:
        supervisor = request.user.supervisor
        if incident.reporter.supervisor != supervisor:
            context = {
                'is_superuser': request.user.is_superuser,
                'is_supervisor': hasattr(request.user, 'supervisor'),
                'user': request.user,
                'error_message': 'You can only view incidents from your team members.'
            }
            return render(request, 'reports/unauthorized.html', context, status=403)
    
    # Get related data
    reporter = incident.reporter
    description = IncidentDescription.objects.filter(incident=incident).first()
    action = ImmediateAction.objects.filter(incident=incident).first()
    consequences = PotentialConsequences.objects.filter(incident=incident).first()
    preventive_measure = PreventiveMeasures.objects.filter(incident=incident).first()
    review = SupervisorReview.objects.filter(incident=incident).first()
    
    context = {
        'incident': incident,
        'reporter': reporter,
        'description': description,
        'action': action,
        'consequences': consequences,
        'preventive_measure': preventive_measure,
        'review': review,
        'is_superuser': request.user.is_superuser,
        'is_supervisor': hasattr(request.user, 'supervisor'),
    }
    return render(request, 'reports/incident_detail.html', context)

@login_required(login_url='/login/')
def export_incidents_excel(request):
    """Export incidents to Excel with date range filtering"""
    # Check if user is superuser
    if not request.user.is_superuser:
        context = {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': hasattr(request.user, 'supervisor'),
            'user': request.user
        }
        return render(request, 'reports/unauthorized.html', context, status=403)
    
    # Get date range from request
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    status_filter = request.GET.get('status', '')
    
    # Base queryset
    incidents = NearMissIncident.objects.all()
    
    # Apply filters
    if date_from:
        incidents = incidents.filter(date_of_near_miss__gte=date_from)
    
    if date_to:
        incidents = incidents.filter(date_of_near_miss__lte=date_to)
    
    if status_filter:
        incidents = incidents.filter(status=status_filter)
    
    # Order by date
    incidents = incidents.order_by('-date_of_near_miss')
    
    # Create workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Near Miss Incidents"
    
    # Create summary sheet
    summary_ws = wb.create_sheet("Summary")
    
    # Add summary information
    summary_ws['A1'] = "Near Miss Report Export Summary"
    summary_ws['A1'].font = Font(bold=True, size=14)
    summary_ws['A3'] = "Export Date:"
    summary_ws['B3'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    summary_ws['A4'] = "Total Records:"
    summary_ws['B4'] = incidents.count()
    summary_ws['A5'] = "Date Range:"
    if date_from and date_to:
        summary_ws['B5'] = f"{date_from} to {date_to}"
    elif date_from:
        summary_ws['B5'] = f"From {date_from}"
    elif date_to:
        summary_ws['B5'] = f"Up to {date_to}"
    else:
        summary_ws['B5'] = "All records"
    
    if status_filter:
        summary_ws['A6'] = "Status Filter:"
        summary_ws['B6'] = status_filter.capitalize()
    
    # Add statistics
    summary_ws['A8'] = "Statistics:"
    summary_ws['A8'].font = Font(bold=True)
    summary_ws['A9'] = "Pending:"
    summary_ws['B9'] = incidents.filter(status='pending').count()
    summary_ws['A10'] = "Approved:"
    summary_ws['B10'] = incidents.filter(status='approved').count()
    summary_ws['A11'] = "Disapproved:"
    summary_ws['B11'] = incidents.filter(status='disapproved').count()
    
    # Adjust summary column widths
    summary_ws.column_dimensions['A'].width = 20
    summary_ws.column_dimensions['B'].width = 30
    
    # Headers for main sheet
    headers = ['Incident ID', 'Reporter Name', 'Job Title', 'Date of Report', 'Time of Report',
               'Date of Near Miss', 'Time of Near Miss', 'Location', 'Equipment Involved',
               'Description', 'Immediate Action', 'Potential Consequences', 'Preventive Measures',
               'Status', 'Supervisor Name', 'Date Reviewed', 'Comments']
    
    # Style headers
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Write data
    row_num = 2
    for incident in incidents:
        # Get related data
        description = IncidentDescription.objects.filter(incident=incident).first()
        action = ImmediateAction.objects.filter(incident=incident).first()
        consequences = PotentialConsequences.objects.filter(incident=incident).first()
        preventive_measure = PreventiveMeasures.objects.filter(incident=incident).first()
        review = SupervisorReview.objects.filter(incident=incident).first()
        
        ws.cell(row=row_num, column=1, value=incident.incident_id)
        ws.cell(row=row_num, column=2, value=incident.reporter.name)
        ws.cell(row=row_num, column=3, value=incident.reporter.job_title)
        ws.cell(row=row_num, column=4, value=str(incident.reporter.date_of_report))
        ws.cell(row=row_num, column=5, value=str(incident.reporter.time_of_report))
        ws.cell(row=row_num, column=6, value=str(incident.date_of_near_miss))
        ws.cell(row=row_num, column=7, value=str(incident.time_of_near_miss))
        ws.cell(row=row_num, column=8, value=incident.location)
        ws.cell(row=row_num, column=9, value=incident.equipment_involved or '')
        ws.cell(row=row_num, column=10, value=description.description if description else '')
        ws.cell(row=row_num, column=11, value=action.action_taken if action else '')
        ws.cell(row=row_num, column=12, value=consequences.consequence if consequences else '')
        ws.cell(row=row_num, column=13, value=preventive_measure.measure if preventive_measure else '')
        ws.cell(row=row_num, column=14, value=incident.status.capitalize())
        ws.cell(row=row_num, column=15, value=review.supervisor_name if review else '')
        ws.cell(row=row_num, column=16, value=str(review.date_reviewed) if review else '')
        ws.cell(row=row_num, column=17, value=review.comments if review else '')
        
        # Add conditional formatting for status
        status_cell = ws.cell(row=row_num, column=14)
        if incident.status == 'pending':
            status_cell.fill = PatternFill(start_color="FFC107", end_color="FFC107", fill_type="solid")
        elif incident.status == 'approved':
            status_cell.fill = PatternFill(start_color="D4EDDA", end_color="D4EDDA", fill_type="solid")
        elif incident.status == 'disapproved':
            status_cell.fill = PatternFill(start_color="F8D7DA", end_color="F8D7DA", fill_type="solid")
        
        row_num += 1
    
    # Adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        for cell in column:
            try:
                if cell.value and len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Freeze the header row
    ws.freeze_panes = 'A2'
    
    # Create filename with date range
    filename = "near_miss_incidents"
    if date_from and date_to:
        filename += f"_{date_from}_to_{date_to}"
    elif date_from:
        filename += f"_from_{date_from}"
    elif date_to:
        filename += f"_upto_{date_to}"
    else:
        filename += "_all_records"
    filename += f"_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    # Create response
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    wb.save(response)
    
    return response

def login_view(request):
    """Custom login view with redirect handling"""
    next_url = request.GET.get('next', '')
    
    print(f"Login view called. Method: {request.method}, Next URL: {next_url}")
    
    if request.method == 'POST':
        print("POST data received:", request.POST)
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        print(f"Attempting to authenticate user: {username}")
        user = authenticate(request, username=username, password=password)
        
        if user:
            print(f"User authenticated successfully: {user.username}")
            print(f"is_superuser: {user.is_superuser}")
            print(f"is_staff: {user.is_staff}")
            print(f"has supervisor: {hasattr(user, 'supervisor')}")
            
            login(request, user)
            
            # Check if there's a next URL and it's safe
            if next_url and next_url.startswith('/'):
                print(f"Redirecting to next URL: {next_url}")
                return redirect(next_url)
            
            # Redirect based on user type
            if user.is_superuser:
                print("Redirecting to admin dashboard")
                return redirect('admin_dashboard')
            elif hasattr(user, 'supervisor'):
                print("Redirecting to incidents list (supervisor)")
                return redirect('incidents_list')
            else:
                print("Redirecting to reporter form")
                return redirect('reporter_form')
        
        print("Authentication failed")
        return render(request, 'reports/login.html', {
            'error': 'Invalid credentials. Please check your username and password.',
            'next': next_url
        })
    
    return render(request, 'reports/login.html', {'next': next_url})

def logout_view(request):
    """Logout view"""
    logout(request)
    return redirect('login')

def test_unauthorized(request):
    """Test view that demonstrates unauthorized access"""
    return render(request, 'reports/unauthorized.html', {
        'is_superuser': request.user.is_superuser if request.user.is_authenticated else False,
        'is_supervisor': hasattr(request.user, 'supervisor') if request.user.is_authenticated else False,
        'user': request.user if request.user.is_authenticated else None
    })
       
def landing_page(request):
    """Landing page with options to login or report incident"""
    # If user is already logged in, redirect based on role
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('admin_dashboard')
        elif hasattr(request.user, 'supervisor'):
            return redirect('incidents_list')
        else:
            return redirect('reporter_form')
    
    return render(request, 'index.html')

