use strict;
use warnings;
use JSON::PP;
use Time::HiRes qw(sleep);
use Encode qw(encode_utf8);
use IPC::Open2;
my ($root,$file) = @ARGV;
die "expected cache and roots output\n" unless defined $file;
open my $list, '<', 'results/project-census.csv' or die $!;
open my $out, '>:raw', $file or die $!;
my $filter = <<'JQ';
[ .issue,.repo,.anchors,.stack,
  ([.features[] | .[33]] | unique),
  [.features | to_entries[] | select(.value[32]!=0.001) | [.key,.value[32]]],
  [.features | to_entries[] | select(.value[17]!=0.001) | [.key,.value[17]]] ]
JQ
die unless <$list> =~ /^issue,repo,/;
print "issue,repo,log_used,log_saved,at_log_limit,frame_used,frame_saved,frame_added,new_roots\n";
print $out "issue\tkind\tposition\tmethod\n";
my %seen;
sub reconstruct {
    my ($k,$pairs,$prefix,$n) = @_;
    die "counter $k" unless $n == @$pairs && $n < 1000;
    my @seq = sort { $b->[1] <=> $a->[1] } @$pairs;
    my @keys;
    for my $i (0..$#seq) {
        my ($key,$r) = @{$seq[$i]};
        die "rank $k" unless abs($r - 1/($i+1)) <= 0.00000050001;
        die "prefix $k" if $i < @$prefix && $key ne $prefix->[$i];
        die "method $k" unless $key =~ /^[^\t\r\n]+\.java:\d+-\d+ [^\t\r\n]+$/;
        push @keys, $key;
    }
    return \@keys;
}
while (<$list>) {
    my ($key,$repo) = split /,/;
    die $key if $seen{$key}++;
    open my $gzip,'-|','gzip','-dc',"$root/remote/$repo/$key.gz" or die $!;
    my $pid = open2(my $from,'<&'.fileno($gzip),'jq','-ce',$filter);
    my $line = <$from> // die $key;
    die "extra input" if <$from>;
    close $from or die $!;
    waitpid $pid, 0;
    die "jq $key" if $?;
    close $gzip or die $key;
    my ($k,$p,$logs,$head,$count,$frames,$anchors) = @{decode_json($line)};
    die $key unless $k eq $key && $repo eq $p && @$count == 1 && @$head == ($count->[0] < 10 ? $count->[0] : 10);
    my $stack = reconstruct($k,$frames,$head,$count->[0]);
    reconstruct($k,$anchors,$logs,scalar @$logs);
    my $limit = @$logs < 6 ? scalar @$logs : 6;
    my (%used,%all);
    for my $kind ('log','frame') {
        my $seq = $kind eq 'log' ? $logs : $stack;
        for my $i (0..$#$seq) {
            my $name = $seq->[$i];
            $all{$name}=1;
            $used{$name}=1 if $i < ($kind eq 'log' ? 6 : 10);
            print $out encode_utf8(join("\t",$k,$kind,$i+1,$name)."\n");
        }
    }
    print join(',', $key,$repo,$limit,scalar @$logs,0+(@$logs == 10),scalar @$head,scalar @$stack,
               scalar(@$stack)-scalar(@$head),scalar(keys %all)-scalar(keys %used)),"\n";
    sleep 0.10;
}
close $out or die $!;
