use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Overlap71 qw(pack_rows compare_rows);
use Digest::SHA qw(sha256_hex);
use List::Util qw(sum);

my ($mode,$path,$width)=@ARGV;
die 'pack AUDIT WIDTH or compare HISTORY WIDTH' unless @ARGV==3 && $width=~/^(12|64)$/;
my $proof=index_by('results/twentythird-digests68.csv','repo');
my $n=sum(map {$_->{candidates}} values %$proof);
die 'count' unless $n==11;
if ($mode eq 'pack') {
    die 'private output' if -t STDOUT;
    my $rows=index_by($path,'issue');
    my @input=map {$rows->{$_}} sort keys %$rows;
    my %counts;
    for my $r (@input) {
        die 'repo' unless exists $proof->{$r->{repo}};
        $counts{$r->{repo}}++;
    }
    die 'selection' if grep {($counts{$_}//0)!=$proof->{$_}{candidates}} keys %$proof;
    my $wire=pack_rows(\@input,$width);
    print sha256_hex($wire)," $wire\n";
} elsif ($mode eq 'compare') {
    open my $h,'<:raw',$path or die $!;
    my $hash=Digest::SHA->new(256)->addfile($h)->hexdigest;
    close $h or die $!;
    die 'prior ledger' unless $hash eq '28432d5eb043ea7a15ee9f186326e4a60c6c943fe50beebba7c164c442cdb05e';
    my $records=index_by($path,'issue');
    die 'history' unless keys(%$records)==5249;
    my @prior=values %$records;
    my $line=<STDIN>;
    die 'input' unless defined $line && !defined <STDIN>;
    chomp $line;
    my ($check,$wire)=split / /,$line,2;
    die 'transport' unless sha256_hex($wire) eq $check;
    my $counts=compare_rows(\@prior,$wire,$n,$width);
    print "channel,earlier,oldValues,new,present,values,priorMatches,withinMatches\n",$counts;
} else {
    die 'mode';
}
