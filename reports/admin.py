from django.contrib import admin
from .models import *

admin.site.register(Reporter)
admin.site.register(NearMissIncident)
admin.site.register(IncidentDescription)
admin.site.register(ImmediateAction)
admin.site.register(PotentialConsequences)
admin.site.register(PreventiveMeasures)
admin.site.register(SupervisorReview)
admin.site.register(Supervisor)