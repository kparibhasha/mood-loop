#include <EFM8LB1.h>
#include <stdio.h>

#define SYSCLK      24500000L  // SYSCLK frequency in Hz
#define BAUDRATE      115200L  // Baud rate of UART in bps

#define LED_R P1_1
#define LED_Y P1_2
#define LED_G P1_5
#define LED_B P1_6

#define BTN1 P3_3
#define BTN2 P3_1
#define BTN3 P3_2
#define SPEAKER P3_7

#define NUM_MOODS  4
#define MOOD_HAPPY 0
#define MOOD_SAD   1
#define MOOD_ANGRY 2
#define MOOD_TIRED 3

char _c51_external_startup (void)
{
	// Disable Watchdog with key sequence
	SFRPAGE = 0x00;
	WDTCN = 0xDE; //First key
	WDTCN = 0xAD; //Second key
  
	VDM0CN |= 0x80;
	RSTSRC = 0x02;

	// Use a 24.5MHz clock
	SFRPAGE = 0x00;
	CLKSEL  = 0x00;
	CLKSEL  = 0x00;
	while ((CLKSEL & 0x80) == 0);
	
	P0MDOUT |= 0x10; // Enable UART0 TX as push-pull output
	XBR0     = 0x01; // Enable UART0 on P0.4(TX) and P0.5(RX)                     
	XBR1     = 0X00;
	XBR2     = 0x40; // Enable crossbar and weak pull-ups

	P1MDOUT |= 0b_0110_0110; // P1.1, P1.2, P1.5, P1.6 as push-pull output
	P3MDOUT |= 0b_1000_0000;
	
	// Configure Uart 0
	SCON0 = 0x10;
	CKCON0 |= 0b_0000_1000 ; // Timer 1 uses the system clock.
	TH1 = 0x100-((SYSCLK/BAUDRATE)/2L);
	TL1 = TH1;      // Init Timer1
	TMOD &= ~0xf0;  // TMOD: timer 1 in 8-bit auto-reload
	TMOD |=  0x20;                       
	TR1 = 1; // START Timer1
	TI = 1;  // Indicate TX0 ready
	
	return 0;
}

// Uses Timer3 to delay <us> micro-seconds. 
void Timer3us(unsigned char us)
{
	unsigned char i;               // usec counter
	
	// The input for Timer 3 is selected as SYSCLK by setting T3ML (bit 6) of CKCON0:
	CKCON0|=0b_0100_0000;
	
	TMR3RL = (-(SYSCLK)/1000000L); // Set Timer3 to overflow in 1us.
	TMR3 = TMR3RL;                 // Initialize Timer3 for first overflow
	
	TMR3CN0 = 0x04;                 // Sart Timer3 and clear overflow flag
	for (i = 0; i < us; i++)       // Count <us> overflows
	{
		while (!(TMR3CN0 & 0x80));  // Wait for overflow
		TMR3CN0 &= ~(0x80);         // Clear overflow indicator
	}
	TMR3CN0 = 0 ;                   // Stop Timer3 and clear overflow flag
}

void waitms (unsigned int ms)
{
	unsigned int j;
	unsigned char k;
	for(j=0; j<ms; j++)
		for (k=0; k<4; k++) Timer3us(250);
}

void WaitXms (unsigned int ms)
{
	unsigned int j;
	for(j=ms; j!=0; j--)
	{
		Timer3us(249);
		Timer3us(249);
		Timer3us(249);
		Timer3us(250);
	}
}
unsigned char brightness = 100; // global so both functions can see it
unsigned char current_mood = 0;

void RunPWM(void)
{
    // Run one PWM cycle for current mood's LED
    LED_R=0; LED_Y=0; LED_G=0; LED_B=0;

    if(brightness > 0)
    {
        switch(current_mood) {
            case MOOD_HAPPY: LED_G=1; break;
            case MOOD_SAD:   LED_B=1; break;
            case MOOD_ANGRY: LED_R=1; break;
            case MOOD_TIRED: LED_Y=1; break;
        }
        Timer3us(brightness);        // ON time
    }
    LED_R=0; LED_Y=0; LED_G=0; LED_B=0;
    Timer3us(100 - brightness);      // OFF time
}

void main (void) 
{
    current_mood = 0;
    brightness = 100;
    LED_R=0; LED_Y=0; LED_G=0; LED_B=0;

    WaitXms(500);
    printf("Mood Tracker\r\n");

    while(1)
    {
        RunPWM(); // keep calling to maintain brightness

        // BTN1 — cycle through moods
        if (BTN1 == 0) {
        	brightness = 100;
            waitms(20);
            if (BTN1 == 0) {
                current_mood = (current_mood + 1) % NUM_MOODS;
                printf("Mood: %d\r\n", current_mood);
                while(BTN1 == 0);
            }
        }

        // BTN2 — confirm and send to PuTTY
        if (BTN2 == 0) {
            waitms(20);
            if (BTN2 == 0) {
                switch(current_mood) {
                    case MOOD_HAPPY: printf("Mood selected: Happy, Intensity: %d%%\r\n", brightness);  break;
                    case MOOD_SAD:   printf("Mood selected: Sad, Intensity: %d%%\r\n", brightness);    break;
                    case MOOD_ANGRY: printf("Mood selected: Angry, Intensity: %d%%\r\n", brightness);  break;
                    case MOOD_TIRED: printf("Mood selected: Tired, Intensity: %d%%\r\n", brightness);  break;
                }
                SPEAKER=1; 
                Timer3us(200);
                SPEAKER=0;
                Timer3us(200);
                while(BTN2 == 0);
            }
        }

        // BTN3 — cycle brightness: 100 -> 75 -> 50 -> 25 -> 100
        if (BTN3 == 0) {
            waitms(20);
            if (BTN3 == 0) {
                if      (brightness == 100) brightness = 35;
                else if (brightness == 35)  brightness = 15;
                else if (brightness == 15)  brightness = 0;
                else                        brightness = 100;
                //printf("Brightness: %d%%\r\n", brightness);
                while(BTN3 == 0);
            }
        }
    }
}