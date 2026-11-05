def user_permissions(request):
    """
    Add user permission info to all templates
    """
    if request.user.is_authenticated:
        return {
            'is_superuser': request.user.is_superuser,
            'is_supervisor': request.user.is_staff,
            'user_type': 'admin' if request.user.is_superuser else ('supervisor' if request.user.is_staff else 'reporter')
        }
    return {
        'is_superuser': False,
        'is_supervisor': False,
        'user_type': 'anonymous'
    }