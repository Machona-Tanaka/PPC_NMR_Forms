from django.shortcuts import render
from django.contrib.auth import logout
from functools import wraps

def supervisor_required(view_func):
    """
    Decorator that checks if the user is a supervisor or admin.
    If not, shows unauthorized page.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated:
            # Check if user is admin or has supervisor profile
            if request.user.is_staff or hasattr(request.user, 'supervisor'):
                return view_func(request, *args, **kwargs)
            else:
                # User is authenticated but not authorized
                context = {
                    'has_supervisor': hasattr(request.user, 'supervisor'),
                    'user': request.user
                }
                return render(request, 'reports/unauthorized.html', context, status=403)
        else:
            # User is not authenticated - redirect to login with next parameter
            from django.shortcuts import redirect
            return redirect(f'/login/?next={request.path}')
    
    return _wrapped_view


def admin_required(view_func):
    """
    Decorator that checks if the user is an admin (superuser).
    If not, shows unauthorized page.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated:
            # Check if user is superuser
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            else:
                # User is authenticated but not admin
                context = {
                    'has_supervisor': hasattr(request.user, 'supervisor'),
                    'user': request.user
                }
                return render(request, 'reports/unauthorized.html', context, status=403)
        else:
            # User is not authenticated - redirect to login with next parameter
            from django.shortcuts import redirect
            return redirect(f'/login/?next={request.path}')
    
    return _wrapped_view


def reporter_or_supervisor_required(view_func):
    """
    Decorator that allows both reporters and supervisors.
    This is for pages that should be accessible to anyone logged in.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated:
            return view_func(request, *args, **kwargs)
        else:
            from django.shortcuts import redirect
            return redirect(f'/login/?next={request.path}')
    
    return _wrapped_view