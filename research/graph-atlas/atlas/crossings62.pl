use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $archive='whole/results/alternatives/original-walks.tsv.gz';
my $inventory=index_by($archive,qw(issue method_id mode));
my $ref=index_by('results/witness-contact.csv',qw(issue method_id mode rule));
my %paths;
for my $v (rows('whole/results/original-witness/steps.csv.gz')) {
    next unless $v->{mode} eq 'receiver' && $v->{rule} eq 'shortest';
    my $k=join '/',@$v{qw(issue method_id mode)};
    my $p=$paths{$k}//=[];
    die $k unless @$p==$v->{step};
    push @$p,$v;
}
my @direct=grep {$inventory->{$_}{root}} keys %paths;
die 'coverage' unless keys(%paths)==509 && @direct==120;
for my $k (@direct) {
    die $k unless $ref->{"$k/shortest"}{status} eq 'direct_root';
    delete $paths{$k};
}
print join(',',qw(issue method_id strict step entry exit name arg_owner callee exit_owner parameter_return
    first_old crosses alternate24 alternate input_file input_line result_file result_line output_file output_line)),"\n";
for my $k (sort keys %paths) {
    my $w=$inventory->{$k};
    my $c=$ref->{"$k/shortest"};
    my $p=$paths{$k};
    die $k unless $c->{status} eq 'reached' && !$w->{root} && $w->{ordinary_route} eq join(' ',map {$_->{id}} @$p)
        && !$c->{ambiguous} && $c->{steps}==$#$p && $w->{ordinary24}==$#$p;
    my (@stack,@wrong);
    my $same=0;
    for my $i (reverse 0..$#$p) {
        my $a=$p->[$i];
        @stack=() if $a->{edge} eq 'load' || $a->{edge} eq 'store';
        if ($a->{edge} eq 'return') {
            push @stack,$i;
        } elsif ($a->{edge} eq 'argument' && @stack) {
            my $j=pop @stack;
            my ($param,$result,$call)=@$p[$i+1,$j,$j+1];
            die "$k unresolved" unless $a->{parallels}==1 && $a->{argument_site}>0 &&
                $param->{op} eq 'parameter' && $result->{op} eq 'result' && $call->{op} eq 'call';
            if ($a->{argument_site}==$call->{id}) {++$same;next}
            my $pass=int($j==$i+3 && $param->{edge} eq 'use' && $p->[$i+2]{op} eq 'read'
                && $p->[$i+2]{edge} eq 'yield' && $param->{owner}==$result->{owner}
                && $param->{id}==$p->[$i+2]{decl} && $p->[$i+2]{owner}==$param->{owner});
            push @wrong,[$i,$a->{argument_site},$call->{id},$result->{name},
                $a->{owner},$param->{owner},$call->{owner},$pass,$c->{first_old},$c->{cross},$w->{walk24},$w->{walk},
                @$a{qw(file line)},@$result{qw(file line)},@$call{qw(file line)}];
        }
    }
    die "$k totals" unless @wrong==$c->{cross} && $same==$c->{same} && !!@wrong==!!$w->{cross};
    for my $d (reverse @wrong) {
        print join(',',@$w{qw(issue method_id strict)},@$d),"\n";
    }
}
