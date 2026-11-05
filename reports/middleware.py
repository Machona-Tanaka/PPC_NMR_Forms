from django.shortcuts import render
from django.urls import resolve
from django.conf import settings

class UnauthorizedAccessMiddleware:
    """
    Middleware to handle unauthorized access globally.
    Catches 403 errors and shows custom unauthorized page.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        # Check if response is a 403 error
        if response.status_code == 403:
            # Check if user is authenticated
            if request.user.is_authenticated:
                context = {
                    'has_supervisor': hasattr(request.user, 'supervisor'),
                    'user': request.user
                }
                return render(request, 'reports/unauthorized.html', context, status=403)
            else:
                # Redirect to login
                from django.shortcuts import redirect
                return redirect(f'/login/?next={request.path}')
        
        return response