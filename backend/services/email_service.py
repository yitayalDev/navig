"""
Email Service Module
Handles sending emails for location sharing
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime


def send_location_email(recipient_email: str, sender_name: str, location_name: str, coords: str, maps_url: str) -> bool:
    """
    Send location via email
    
    Args:
        recipient_email: Email address of the recipient
        sender_name: Name of the person sharing location
        location_name: Name of the location being shared
        coords: Coordinates in "lat,lng" format
        maps_url: Google Maps URL
        
    Returns:
        bool: True if email sent successfully, False otherwise
    """
    try:
        # Get SMTP configuration from environment
        smtp_host = os.getenv('SMTP_HOST', 'smtp.gmail.com')
        smtp_port = int(os.getenv('SMTP_PORT', '587'))
        smtp_user = os.getenv('SMTP_USER')
        smtp_pass = os.getenv('SMTP_PASS')
        
        if not smtp_user or not smtp_pass:
            print("SMTP credentials not configured")
            return False
        
        # Create message
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f'Location Shared by {sender_name}'
        msg['From'] = smtp_user
        msg['To'] = recipient_email
        
        # Create HTML and plain text versions
        text_body = f"""
{sender_name} has shared a location with you!

Location: {location_name}
Coordinates: {coords}

View on Google Maps: {maps_url}

Shared on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        html_body = f"""
<html>
<body>
    <h2>Location Shared with You</h2>
    <p><strong>{sender_name}</strong> has shared a location with you!</p>
    
    <div style="margin: 20px 0; padding: 15px; background-color: #f5f5f5; border-radius: 8px;">
        <h3 style="margin-top: 0;">📍 {location_name}</h3>
        <p><strong>Coordinates:</strong> {coords}</p>
        <p>
            <a href="{maps_url}" style="display: inline-block; padding: 10px 20px; background-color: #4285f4; color: white; text-decoration: none; border-radius: 5px;">
                Open in Google Maps
            </a>
        </p>
    </div>
    
    <p style="color: #666; font-size: 12px;">
        Shared on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    </p>
</body>
</html>
"""
        
        # Attach parts
        msg.attach(MIMEText(text_body, 'plain'))
        msg.attach(MIMEText(html_body, 'html'))
        
        # Send email
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        
        print(f"Email sent successfully to {recipient_email}")
        return True
        
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False
