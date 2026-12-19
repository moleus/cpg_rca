use strict;
use warnings;
print "scenario,expected_bytes,copied_bytes,next_input_tag,input_aligned,remaining_for_reader,reader\n";
for my $sample (['unknown',127],['valid_zero',0],['same_as_next',2]) {
    my ($name,$high)=@$sample;
    my $watermark=pack('CNN',2,0,500);
    my $record=pack('CN7',3,0,500,0,99,$high<<24,42,1);
    my $input=$record.$watermark;
    for my $n (16,28) {
        my $consumed=1+$n;
        my $next=ord(substr($input,$consumed,1));
        my $ok=$consumed==length($record) ? 1:0;
        my $dst=substr($input,0,$consumed);
        my $remaining=length($dst)-1;
        die $name unless $next==($ok ? 2:$high) && $remaining==$n;
        print join(',',$name,28,$n,$next,$ok,$remaining,$ok?'complete':'short'),"\n";
    }
    die $name unless length($watermark)==9 && substr($input,0,29) eq $record;
}
my $status=pack('CN',4,1);
my $both=$status.pack('CNN',2,0,500);
die unless ord(substr($both,5,1))==2;
print "status,4,4,2,1,4,complete\n";
