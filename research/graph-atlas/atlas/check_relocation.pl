use strict;
use warnings;
use Digest::SHA qw(sha256_hex);
my $cache=shift or die "expected working archive directory";
my $wave=shift // 'ninth';
die "intake" unless $wave eq 'ninth' || $wave eq 'tenth';
my ($versions_file,$expected)=$wave eq 'ninth' ? ('project',215) : ('tenth',180);
my %pins;
open my $pairs,'<',"results/$wave-pairs.csv" or die $!;
<$pairs>;
while (<$pairs>) {
    my ($k,$repo,$parent)=(split /,/)[0,1,6];
    die $k if exists $pins{$k};
    $pins{$k}=[$repo,$parent];
}
open my $versions,'<',"results/$versions_file-versions.csv" or die $!;
while (<$versions>) {
    my ($k,$repo,$dataset,$ancestor)=(split /,/)[0,1,2,7];
    next unless $dataset eq $wave;
    die $k unless $pins{$k}[0] eq $repo && @{$pins{$k}} == 2 && $ancestor =~ /^[0-9a-f]{40}$/;
    push @{$pins{$k}},$ancestor;
}
my $folder="whole/results/$wave";
open my $aligned,'<',"$folder/alignment.csv" or die $!;
<$aligned>;
my %seen;
while (<$aligned>) {
    my ($k,$repo,$ancestor,$parent)=split /,/;
    die $k if $seen{$k}++ || join(' ',@{$pins{$k}}) ne "$repo $parent $ancestor";
}
die "intake mismatch" unless keys(%seen)==$expected && keys(%pins)==$expected;
my ($previous,$lines);
sub source {
    my ($repo,$rev,$path)=@_;
    die $path unless $path =~ m{^[^:\r\n\t]+\.java$} && $rev =~ /^[a-f0-9]{40}$/;
    open my $git,'-|','git','--no-replace-objects','-C',"$cache/$wave/$repo.git",'cat-file','blob',"$rev:$path" or die $!;
    my @text=<$git>;
    close $git or die "$rev:$path";
    s/\r?\n$// for @text;
    return \@text;
}
open my $f,'<',"$folder/alignment-records.csv" or die $!;
<$f>;
my %counts;
print "issue,repo,path,original,relocated,parent_match,original_sha256,old_position_sha256,offset_copies\n";
while (<$f>) {
    chomp;
    my @row=split /,/,$_,-1;
    die "schema" if @row!=10 || /"/;
    my ($k,$kind,undef,$status,$n,$now,$path,$a,$b,$m)=@row;
    next unless $kind eq 'frame' && $m && $m != $n;
    my ($repo,$parent,$ancestor)=@{$pins{$k}};
    die $k unless $n>0 && $m>0 && $a eq 'unique' && (!$now || $now eq $path);
    my $id="$k $path";
    if (!defined($previous) || $id ne $previous) {
        $lines=[source($repo,$ancestor,$path),source($repo,$parent,$path)];
        $previous=$id;
    }
    my ($then,$current)=@$lines;
    die $k unless $n<=@$then && $m<=@$current && $then->[$n-1] eq $current->[$m-1];
    my $text=$then->[$n-1];
    my $old=$current->[$n-1];
    if ($b eq 'unique') {
        die $k unless $status eq 'different_line' && defined($old) && $text ne $old;
        $counts{$k}[1]++;
    } else {
        die $k unless $status eq 'earlier_only';
        $counts{$k}[0]++;
    }
    my $copies=grep { $_ eq $text } @$current;
    print join(',',$k,$repo,$path,$n,$m,$b,sha256_hex($text),defined($old)?sha256_hex($old):'',$copies),"\n";
}
open my $frames,'<',"$folder/alignment-frames.csv" or die $!;
<$frames>;
while (<$frames>) {
    chomp;
    my ($k,$nt,$miss,$wrong)=(split /,/)[0,7,8,9];
    die $k unless delete($seen{$k}) && $miss+$wrong==$nt &&
        ($counts{$k}[0]//0)==$miss && ($counts{$k}[1]//0)==$wrong;
}
die "missing alignment rows" if keys %seen;
