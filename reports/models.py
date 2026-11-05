from django.db import models
from django.contrib.auth.models import User

class Reporter(models.Model):
    reporter_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    job_title = models.CharField(max_length=255)
    date_of_report = models.DateField()
    time_of_report = models.TimeField()
    supervisor = models.ForeignKey('Supervisor', on_delete=models.SET_NULL, null=True, blank=True, related_name='reporters')
    
    class Meta:
        db_table = 'Reporter'
    
    def __str__(self):
        return self.name

class NearMissIncident(models.Model):
    incident_id = models.AutoField(primary_key=True)
    reporter = models.ForeignKey(Reporter, on_delete=models.CASCADE)
    date_of_near_miss = models.DateField()
    time_of_near_miss = models.TimeField()
    location = models.CharField(max_length=255)
    equipment_involved = models.CharField(max_length=255, blank=True, null=True)
    status = models.CharField(max_length=20, default='pending')  # pending, approved, disapproved
    photo = models.ImageField(upload_to='incident_photos/', null=True, blank=True)  # NEW FIELD
    photo_caption = models.CharField(max_length=255, blank=True, null=True)  # Optional caption
    
    class Meta:
        db_table = 'NearMissIncident'
    
    def __str__(self):
        return f"Incident {self.incident_id} - {self.date_of_near_miss}"
    
class IncidentDescription(models.Model):
    description_id = models.AutoField(primary_key=True)
    incident = models.ForeignKey(NearMissIncident, on_delete=models.CASCADE)
    description = models.TextField()
    
    class Meta:
        db_table = 'IncidentDescription'

class ImmediateAction(models.Model):
    action_id = models.AutoField(primary_key=True)
    incident = models.ForeignKey(NearMissIncident, on_delete=models.CASCADE)
    action_taken = models.TextField()
    
    class Meta:
        db_table = 'ImmediateAction'

class PotentialConsequences(models.Model):
    consequence_id = models.AutoField(primary_key=True)
    incident = models.ForeignKey(NearMissIncident, on_delete=models.CASCADE)
    consequence = models.TextField()
    
    class Meta:
        db_table = 'PotentialConsequences'

class PreventiveMeasures(models.Model):
    measure_id = models.AutoField(primary_key=True)
    incident = models.ForeignKey(NearMissIncident, on_delete=models.CASCADE)
    measure = models.TextField()
    
    class Meta:
        db_table = 'PreventiveMeasures'

class SupervisorReview(models.Model):
    review_id = models.AutoField(primary_key=True)
    incident = models.ForeignKey(NearMissIncident, on_delete=models.CASCADE)
    supervisor_name = models.CharField(max_length=255)
    date_reviewed = models.DateField()
    comments = models.TextField()
    
    class Meta:
        db_table = 'SupervisorReview'

class Supervisor(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    
    def __str__(self):
        return self.name