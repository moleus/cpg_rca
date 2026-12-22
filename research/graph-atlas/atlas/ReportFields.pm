package ReportFields;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use JSON::PP qw(decode_json);
our @EXPORT_OK=qw(fields);

sub fields {
    my ($dir,$k)=@_;
    my ($prefix)=$k=~/^([A-Z0-9]+)-\d+$/ or die $k;
    my @pages=sort glob "$dir/jira/$prefix/*.json";
    die $k unless @pages;
    open my $h,'-|','rg','-j1','-l','--no-config','--color','never',qq{"key"\\s*:\\s*"$k"},@pages or die $!;
    chomp(my @pages_hit=<$h>);
    close $h or die "$k pages";
    die "$k pages" unless @pages_hit==1;
    open my $q,'-|','jq','-c','--arg','k',$k,'.issues[] | select(.key == $k) | .fields',$pages_hit[0] or die $!;
    my @rows=<$q>;
    close $q or die $k;
    die $k unless @rows==1;
    return decode_json($rows[0]);
}
1;
